"""Historical CIO: read-only evidence, bounded user/session memory, optional explanations."""
import json
import os
import re
import threading
import time
import uuid
from collections import OrderedDict, deque
from api_errors import APIError
from services.analytics import SOURCE, LIMITATIONS


class ConversationStore:
    def __init__(self):
        self.sessions, self.lock = OrderedDict(), threading.RLock()

    def session(self, user, conversation):
        try:
            if str(uuid.UUID(conversation)) != conversation:
                raise ValueError()
        except (TypeError, ValueError):
            raise APIError("INVALID_CONVERSATION", "A valid conversation identifier is required.") from None
        with self.lock:
            now = time.monotonic()
            for key in list(self.sessions):
                if now - self.sessions[key]["last"] > 1800:
                    del self.sessions[key]
            key = (user, conversation)
            context = self.sessions.setdefault(key, {"history": deque(maxlen=20), "state": None, "states": [],
                "metric": "totalCrime", "last": now, "lock": threading.RLock()})
            context["last"] = now
            self.sessions.move_to_end(key)
            while len(self.sessions) > 200:
                self.sessions.popitem(last=False)
            return context


def sarvam_explanation(messages):
    key = os.getenv("SARVAM_API_KEY")
    if not key:
        raise APIError("AI_UNAVAILABLE", "Optional AI explanation service is not configured.", 503)
    try:
        from sarvamai import SarvamAI
        response = SarvamAI(api_subscription_key=key, timeout=8).chat.completions(
            model="sarvam-105b", messages=messages, max_tokens=700)
        text = response.choices[0].message.content
        if not isinstance(text, str) or not text.strip():
            raise ValueError()
        return text[:4000]
    except APIError:
        raise
    except Exception:
        raise APIError("AI_UNAVAILABLE", "Optional AI explanation service temporarily unavailable.", 503) from None


class CrimeOfficer:
    def __init__(self, analytics, *, provider=None, external_enabled=False, population=None):
        self.analytics, self.store = analytics, ConversationStore()
        self.provider = provider or sarvam_explanation
        self.external_enabled = external_enabled
        self.population = population

    def chat_with_metadata(self, message, *, user_id, conversation_id):
        if not isinstance(message, str) or not 1 <= len(message.strip()) <= 2000:
            raise APIError("INVALID_MESSAGE", "Message must contain 1–2000 characters.")
        session = self.store.session(user_id, conversation_id)
        with session["lock"]:
            result = self._answer(message.strip(), session, conversation_id)
            result['evidence']['readerMode'] = self.analytics.reader_mode
            if self.analytics.reader_mode == 'temporal':
                result['evidence']['acceptedRevisionId'] = self.analytics.temporal_reader().active()['revision']['id']
            return result

    def _answer(self, message, session, conversation_id):
        # Forecast intent is resolved before historical lookup or optional LLM calls.
        # No model-generated number can be substituted when the registry declines.
        text = message.lower()
        if re.search(r'\b(forecast\w*|predict\w*|future)\b|next\s+year', text) and not (
            ('population' in text or 'census' in text) and 'crime' not in text
        ):
            service = getattr(self, 'forecasts', None)
            if service is None:
                return self._finish('Aggregate crime forecasting is unavailable; no eligible evaluated model is selected.', message, session, conversation_id, 'FORECAST_UNAVAILABLE', {}, available=False)
            target = 'cyber' if 'cyber' in text else 'women' if 'women' in text else 'sll' if 'sll' in text else 'total'
            if re.search(r'\b(murder|rape|burglary|person|individual|patrol|policing|risk score|rate)\b',text):
                return self._finish('That forecasting task is unsupported. Only evaluated aggregate registered-count outputs may be retrieved; no individual risk or enforcement recommendations are generated.',message,session,conversation_id,'FORECAST_UNAVAILABLE',{},available=False)
            years = sorted({int(y) for y in re.findall(r'\b(?:19|20)\d{2}\b',text)})
            names = [j['canonicalName'] for j in self.analytics.temporal_reader().jurisdictions() if j['canonicalName'] in text] if self.analytics.reader_mode=='temporal' else []
            if len(names)>1 or len(years)>1:
                return self._finish('Choose one aggregate jurisdiction and one next reporting period for forecasting.',message,session,conversation_id,'FORECAST_UNAVAILABLE',{},available=False)
            try:
                forecast = service.result(target,names[0] if names else 'national',years[0] if years else None)
            except APIError as error:
                return self._finish(error.message,message,session,conversation_id,'FORECAST_UNAVAILABLE',{},available=False)
            ok=forecast['availability']=='available'
            reply=(f"Evaluated aggregate forecast: {forecast['pointEstimate']:,.0f} registered cases for reporting year {forecast['targetPeriod']}; model {forecast['modelId']}, cutoff {forecast['trainingCutoff']}. " if ok else f"No eligible crime forecast is available for reporting year {forecast['targetPeriod']}. ")
            reply+='; '.join(forecast['limitations'])+' Reasons: '+', '.join(forecast['reasons'])
            result=self._finish(reply,message,session,conversation_id,'MODEL_FORECAST' if ok else 'FORECAST_UNAVAILABLE',{'forecast':forecast},available=ok)
            result['evidence'].update(source='Verified local forecasting registry',crimeRevisionId=forecast['crimeRevisionId'],limitations=forecast['limitations'])
            return result
        modern = self.analytics.modern()
        if modern:
            return self._official_answer(message, session, conversation_id, modern)
        text = message.lower()
        years = sorted(set(int(y) for y in re.findall(r"\b(?:19|20)\d{2}\b", text)))
        latest = bool(re.search(r"\b(latest|current|today|live|recent|news|now)\b", text))
        population_query = "population" in text or "census" in text
        if latest or any(y not in ((2011, 2022) if population_query else (2020, 2021, 2022)) for y in years):
            reply = "Current information is unavailable here. This database contains retained historical 2020–2022 registered-crime statistics; no newer events or source URLs have been verified."
            return self._finish(reply, message, session, conversation_id, "LIVE_INTELLIGENCE", {}, available=False)
        if any(term in text for term in ("murder", "rape", "cybercrime", "cyber crime", "burglary", "financial fraud")):
            return self._finish("That crime-category metric is not present in this historical dataset. It contains aggregate IPC+SLL counts and crimes against women, not a verified category breakdown.", message, session, conversation_id, "UNSUPPORTED_METRIC", {}, available=False)
        if "women" in text and re.search(r"\brates?\b", text):
            return self._finish("A population-normalized crimes-against-women rate is unavailable: a compatible female-population denominator was not recovered. Reported counts for 2022 are available.", message, session, conversation_id, "UNSUPPORTED_METRIC", {}, available=False)
        states = self.analytics.states()
        mentioned = sorted([s["name"] for s in states if re.search(r"(?<![a-z])" + re.escape(s["name"]) + r"(?![a-z])", text)], key=lambda name: text.index(name))
        metric = ("womenCrime" if "women" in text else "chargesheetRate" if "chargesheet" in text
                  else "crimeRate" if "rate" in text else session["metric"] if re.match(r"^(and|what about|how about|same)", text) else "totalCrime")
        years = years or [2022]
        if not population_query and metric != "totalCrime" and years != [2022]:
            return self._finish("This metric is available only for 2022 in the recovered application baseline. Annual aggregate registered-crime counts cover 2020–2022.", message, session, conversation_id, "UNAVAILABLE_YEAR", {}, available=False)
        if population_query:
            metric = "population2011" if "2011" in text else "population2022Persons"
            # A population reference year is not a request for a crime reporting year.
        followup = bool(re.match(r"^(and|what about|how about|same)", text))
        if not mentioned and followup:
            mentioned = session["states"]
        session["states"] = mentioned
        national = not mentioned
        if len(mentioned) >= 2 or "compare" in text and len(mentioned) == 2:
            rows, intent = self.analytics.comparison(mentioned[0], mentioned[1]), "COMPARE"
        elif mentioned:
            rows, intent = [next(s for s in states if s["name"] == mentioned[0])], "STATE_DATA"
            session["state"] = mentioned[0]
        else:
            rows, intent = [], "NATIONAL_DATA"
            session["state"] = None
        session["metric"] = metric
        context, lines = {}, []
        if re.search(r"\b(top|highest|rank)\b", text):
            limit_match = re.search(r"\btop\s+(\d+)\b", text)
            limit = int(limit_match[1]) if limit_match else 5
            ranking = self.analytics.rankings(metric, limit)
            context, intent = {"rankings": ranking}, "TOP_STATES"
            lines = [f"{r['name'].title()}: {r['value']:,.2f} ({r['unit']}, 2022)." for r in ranking]
        elif national:
            summary = self.analytics.national()
            context = {"scope": "National", "metrics": summary}
            if metric == "totalCrime":
                lines = []
                for y in years:
                    value = next(h['value'] for h in summary['history'] if h['year'] == y)
                    lines.append(f"{y}: {value:,} registered crimes across 36 jurisdictions." if value is not None else f"{y}: data unavailable; national coverage is incomplete.")
            elif metric == "womenCrime":
                value = summary['totalWomenCrime']
                lines = [f"2022: {value:,} reported crimes against women across 36 jurisdictions." if value is not None else "2022 women-crime count unavailable; national coverage is incomplete."]
            elif metric == "crimeRate":
                value = summary['derivedCrimeRate']
                lines = [f"2022 derived rate: {value:.2f} registered crimes per 100,000 projected persons. This is calculated from retained 2022 counts and population, not a source-published national rate." if value is not None else "2022 derived rate unavailable; compatible denominators or counts are missing."]
            else:
                lines = ["That national metric is unavailable; state percentages are not averaged and missing denominators are not invented."]
        else:
            context = {"states": rows, "years": years, "metric": metric}
            for state in rows:
                if metric == "totalCrime":
                    lines.extend(f"{state['name'].title()}, {y}: {state[f'crime{y}']:,} registered crimes." if state[f"crime{y}"] is not None else f"{state['name'].title()}, {y}: data unavailable." for y in years)
                else:
                    value = state.get(metric)
                    unit = "persons, Census 2011 (boundary qualification applies)" if metric == "population2011" else "persons, projected 2022" if metric == "population2022Persons" else "reported cases" if metric == "womenCrime" else "percent" if metric == "chargesheetRate" else "registered cases per lakh persons"
                    lines.append(f"{state['name'].title()}: {value:,.2f} {unit}." if value is not None else f"{state['name'].title()}: data unavailable for {metric}.")
        reply = "Historical database evidence (2020–2022):\n" + "\n".join(lines) + "\nSource: " + SOURCE + ". Not independently source-certified."
        explanation = None
        if self.external_enabled and re.search(r"\b(explain|why|recommend)\b", text):
            messages = [{"role": "system", "content": "Explain the supplied historical evidence only. Do not invent statistics, causes, current events or URLs. Experimental model outputs are not established risk."}]
            messages.extend(list(session["history"])[-8:])
            messages.append({"role": "user", "content": json.dumps({"question": message, "evidence": context})[:12000]})
            explanation = self.provider(messages)
        result = self._finish(reply, message, session, conversation_id, intent, context)
        result["aiExplanation"] = {"text": explanation, "verified": False, "kind": "optional-model-generated-explanation"} if explanation else None
        return result

    def _official_answer(self, message, session, conversation_id, modern):
        from phase5.reader import ModernAnalytics, LIMITS
        text = message.lower()
        years = sorted({int(y) for y in re.findall(r'\b(?:19|20)\d{2}\b', text)})
        available = modern.years()
        if years == [2011] and ('population' in text or 'census' in text):
            jurisdictions = modern.reader.jurisdictions()
            population = {o['jurisdictionId']:o for o in modern.reader.population(year=2011)}
            names = [j['canonicalName'] for j in jurisdictions if j['canonicalName'] in text]
            rows = [{'name':j['canonicalName'], 'population2011':population[j['id']].get('value'), 'quality':population[j['id']]['qualityFlags']} for j in jurisdictions if j['canonicalName'] in names]
            if rows:
                reply = '; '.join(r['name'].title() + ': ' + (format(r['population2011'], ',') if r['population2011'] is not None else 'Unavailable') for r in rows)
            else:
                reply = 'A complete compatible national Census aggregation is unavailable from this retained State join'
            reply += ' (Census reference year 2011). Retained repository Census join; historical boundaries apply, not a denominator for newer-year crime rates.'
            result = self._finish(reply, message, session, conversation_id, 'STATE_DATA' if rows else 'UNAVAILABLE_METRIC', {'states':rows,'referenceYear':2011}, available=bool(rows) and all(r['population2011'] is not None for r in rows))
            result['evidence'].update(referenceYears=[2011], sourceUrls=[], source='Retained Census 2011 repository join; not independently government-source-certified', limitations=['Historical Census boundary qualifications apply; unavailable joins are not zero.'])
            session['states'] = names
            return result
        if self.population is not None and ('population' in text or 'census' in text) and 'crime' not in text and 'rate' not in text and (
            not years or any(y not in available for y in years) or re.search(r'\b(current|live|today|now|estimate|projected|projection|growth|births|deaths)\b', text)
        ):
            if re.search(r'\b(births|deaths)\b', text) and re.search(r'\b(live|today|now|right now)\b', text):
                result = self._finish('Real-time birth and death counts are unavailable; the population engine evaluates official projection models deterministically and does not invent live birth or death events.', message, session, conversation_id, 'UNSUPPORTED_DEMOGRAPHIC', {}, available=False)
                result['evidence'].update(source='Phase 7 Population Intelligence policy', limitations=['No live vital-registration sensor is connected.'])
                return result
            jurisdictions = modern.reader.jurisdictions()
            names = [j['canonicalName'] for j in jurisdictions if re.search(r"(?<![a-z])" + re.escape(j['canonicalName']) + r"(?![a-z])", text)]
            try:
                target_at = f"{years[-1]}-07-01T00:00:00+05:30" if years else None
                if names:
                    est = self.population.jurisdiction_estimate(names[0], at=target_at)
                    scope_label = est['jurisdictionName'].title()
                else:
                    req_src = 'mohfw-ncp-2020' if 'mohfw' in text else ('un-wpp-2024-medium' if ('wpp' in text or 'united nations' in text) else None)
                    est = self.population.national_estimate(source=req_src, at=target_at)
                    scope_label = 'India'
                cls_label = 'projected population' if est['estimateClassification'] == 'projected-future-population' else 'model-estimated population'
                comp = est.get('comparisonSeries')
                comp_note = f" Alternative nationally consistent GoI series ({comp['sourceSeries']}): {comp['estimatedPopulationRounded']:,} persons." if comp else ''
                reply = (
                    f"{scope_label} {cls_label} [{est['estimateClassification']}] at {est['estimationTimestamp']}: {est['estimatedPopulationRounded']:,} persons "
                    f"(net model change {est['netChangePerDay']:+,.1f}/day, {est['slopePerSecond']:+.4f}/sec). "
                    f"Source: {est['sourceSeries']} ({est['sourceEdition']}); methodology: {est['modelName']} ({est['interpolationMethod']}), "
                    f"interval {est['interval']['startDate'][:10]} to {est['interval']['endDate'][:10]}. "
                    f"Qualification: {est['coverageQualification']}.{comp_note} "
                    f"This is a demographic projection estimate, not a live Census count or evidence of crime causation."
                )
                result = self._finish(reply, message, session, conversation_id, 'POPULATION_PROJECTION', {'populationEstimate': est}, available=True)
                result['evidence'].update(
                    referenceYears=list(range(2011, 2037)),
                    sourceUrls=[u for u in [est['provenance'].get('url')] if u],
                    source=f"{est['sourceSeries']} ({est['sourceEdition']})",
                    limitations=est['limitations'],
                )
                session['states'] = names
                return result
            except APIError as err:
                result = self._finish(f"Demographic estimate unavailable: {err.message}", message, session, conversation_id, 'UNSUPPORTED_DEMOGRAPHIC', {}, available=False)
                result['evidence'].update(source='Phase 7 Population Intelligence Engine', limitations=['Unsupported timestamps or missing snapshots are not extrapolated.'])
                return result
        if any(y not in available for y in years) or re.search(r'\b(live|today|news|right now)\b', text):
            result = self._finish(f'Latest accepted annual reporting year: {max(available)}. Current events and requested newer periods are unavailable; no extrapolation is provided.', message, session, conversation_id, 'UNAVAILABLE_YEAR', {}, available=False)
        else:
            year = years[-1] if years else max(available) if re.search(r'\b(latest|current|recent)\b', text) else modern.selected_year()
            selected = ModernAnalytics(self.analytics, year)
            modern = selected  # Reply and source metadata share one pinned accepted revision.
            states = selected.states()
            names = [s['name'] for s in states if s['name'] in text]
            if not names and re.match(r'^(and|what about|how about|same)', text): names = session.get('states', [])
            session['states'] = names
            metric = 'cyberCrime' if 'cyber' in text else 'womenCrime' if 'women' in text else 'chargesheetRate' if 'chargesheet' in text else 'crimeRate' if 'rate' in text else 'populationPersons' if 'population' in text else 'totalCrime'
            if any(term in text for term in ('murder', 'rape', 'burglary', 'conviction', 'arrests')):
                result = self._finish('This category or measure has not been independently ingested; values are unavailable.', message, session, conversation_id, 'UNAVAILABLE_METRIC', {}, available=False)
            else:
                if names:
                    rows = [s for s in states if s['name'] in names]
                    context = {'states':rows, 'referenceYear':year}
                    reply = '; '.join(s['name'].title() + ': ' + (format(s[metric], ',.2f') if s.get(metric) is not None else 'Unavailable') for s in rows)
                else:
                    summary = selected.national()
                    key = {'womenCrime':'totalWomenCrime','cyberCrime':'totalCyberCrime','crimeRate':'derivedCrimeRate','populationPersons':'populationPersons','totalCrime':'totalCrime'}.get(metric)
                    value = summary.get(key) if key else None
                    context = {'metrics':summary, 'referenceYear':year}
                    reply = 'India: ' + (format(value, ',.2f') if value is not None else 'Unavailable')
                reply += f' ({metric}, reporting year {year}). ' + ('Published 2024 rates use their stated population denominators. ' if 'rate' in metric.lower() else '')
                reply += LIMITS[1] if year == 2024 else 'Historical annual registered cases; no live crime activity is inferred.'
                result = self._finish(reply, message, session, conversation_id, 'STATE_DATA' if names else 'NATIONAL_DATA', context)
        metadata = modern.metadata()
        result['evidence'].update(referenceYears=available, sourceUrls=[s['url'] for s in metadata['sources'] if s.get('url')], limitations=LIMITS, source='Accepted graph evidence; official NCRB additions and qualified retained history')
        return result

    @staticmethod
    def _finish(reply, message, session, conversation_id, intent, context, available=True):
        session["history"].append({"role": "user", "content": message[:2000]})
        session["history"].append({"role": "assistant", "content": reply[:2000]})
        return {"reply": reply, "conversationId": conversation_id, "intent": intent, "historicalContext": context,
                "evidence": {"available": available, "source": SOURCE, "referenceYears": [2020, 2021, 2022], "sourceUrls": [], "limitations": LIMITATIONS},
                "retrieval": {"required": intent == "LIVE_INTELLIGENCE", "succeeded": False, "sources": [], "confidence": "Unavailable", "notice": "Live external retrieval is not enabled in Phase 3."}}
