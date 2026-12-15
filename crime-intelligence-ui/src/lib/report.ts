import { jsPDF } from "jspdf";
import type { ReportPacket } from "./api";
import { formatMetric } from "./metrics.ts";

export function buildHistoricalReport(packet: ReportPacket): jsPDF {
  if (
    !packet ||
    packet.schemaVersion !== 1 ||
    !packet.states.length ||
    packet.metrics.totalCrime === null ||
    !packet.metrics.coverage.complete
  )
    throw new Error("Report unavailable: historical data is incomplete.");
  const pdf = new jsPDF({ orientation: "portrait", unit: "mm", format: "a4" });
  const navy = [15, 23, 42] as const,
    cyan = [8, 145, 178] as const;
  pdf.setFillColor(...navy);
  pdf.rect(0, 0, 210, 297, "F");
  pdf.setFillColor(185, 28, 28);
  pdf.rect(0, 0, 210, 10, "F");
  pdf.setTextColor(255, 255, 255);
  pdf.setFont("helvetica", "bold");
  pdf.setFontSize(24);
  pdf.text("CrimeIntel", 15, 55);
  pdf.text("Historical Intelligence Briefing", 15, 72);
  pdf.setFontSize(12);
  pdf.setFont("helvetica", "normal");
  pdf.text(`Reference period: ${packet.referencePeriod.replace("–", "-")}`, 15, 95);
  pdf.text(pdf.splitTextToSize(`Scope: ${packet.scope}`, 178), 15, 108);
  pdf.text(`Generated: ${packet.generatedAt}`, 15, 135);
  pdf.text("Retained historical evidence. No live crime intelligence.", 15, 150);
  pdf.addPage();
  let y = 20;
  const line = (text: string, heading = false) => {
    const lines = pdf.splitTextToSize(text.replaceAll("–", "-"), 178) as string[];
    for (const row of lines) {
      if (y > 270) {
        pdf.addPage();
        y = 20;
      }
      const color = heading ? cyan : navy;
      pdf.setTextColor(color[0], color[1], color[2]);
      pdf.setFontSize(heading ? 13 : 10);
      pdf.setFont("helvetica", heading ? "bold" : "normal");
      pdf.text(row, 15, y);
      y += heading ? 8 : 5;
    }
    y += 3;
  };
  const year = packet.metrics.referenceYear;
  line("Historical summary", true);
  line(`${year} registered crimes: ${formatMetric(packet.metrics.totalCrime)}`);
  line(`${year} reported crimes against women: ${formatMetric(packet.metrics.totalWomenCrime)}`);
  line(
    `Combined registered crimes (only compatible periods): ${formatMetric(packet.metrics.combinedHistoricalCrime)}`,
  );
  line(
    `Coverage: ${packet.metrics.coverage.jurisdictions}/${packet.metrics.coverage.expected} jurisdictions`,
  );
  line(
    `Derived ${year} rate per 100,000 projected persons: ${formatMetric(packet.metrics.derivedCrimeRate, 2)}`,
  );
  line("This derived rate is not a source-published rate. State percentages are not averaged.");
  line("Annual registered-crime totals", true);
  for (const row of packet.metrics.history)
    line(`${row.name}: ${formatMetric(row.value)} registered crimes`);
  line("Source and limitations", true);
  line(packet.source);
  line(packet.populationDenominator);
  for (const limitation of packet.limitations) line(limitation);
  for (const source of packet.sourceMetadata ?? []) {
    line(`${source.title}${source.table ? ` (Table ${source.table})` : ""}`);
    line(
      `Retrieved: ${source.retrievedAt ?? "Unavailable"}; publication date: ${source.publicationDateStatus ?? "Unavailable"}`,
    );
    if (source.contentSha256) line(`Source SHA-256: ${source.contentSha256}`);
  }
  if (packet.sourceUrls.length) {
    for (const url of packet.sourceUrls) line(url);
  } else line("Original government download URLs and table identifiers unavailable.");
  for (const state of packet.states) {
    // Keep each jurisdiction's label, figures and qualifications together.
    const blockText = [
      state.name.toUpperCase(),
      `${year} registered crimes: ${formatMetric(state.totalCrime)}; women-crime cases: ${formatMetric(state.womenCrime)}`,
      `Source-published ${year} crime rate per lakh: ${formatMetric(state.crimeRate, 1)}; chargesheet rate (%): ${formatMetric(state.chargesheetRate, 1)}`,
      `Selected-year projected population: ${formatMetric(state.populationPersons ?? (year === 2022 ? state.population2022Persons : null))} persons (${year})`,
      `2011 Census population (not a same-year denominator): ${formatMetric(state.population2011)}`,
      `Quality limitations: ${state.quality.join(", ")}`,
    ];
    const blockHeight =
      11 +
      blockText
        .slice(1)
        .reduce((height, text) => height + pdf.splitTextToSize(text, 178).length * 5 + 3, 0);
    if (y + blockHeight > 270) {
      pdf.addPage();
      y = 20;
    }
    line(state.name.toUpperCase(), true);
    line(
      `${year} registered crimes: ${formatMetric(state.totalCrime)}; women-crime cases: ${formatMetric(state.womenCrime)}`,
    );
    line(
      `Source-published ${year} crime rate per lakh: ${formatMetric(state.crimeRate, 1)}; chargesheet rate (%): ${formatMetric(state.chargesheetRate, 1)}`,
    );
    line(
      `Selected-year projected population: ${formatMetric(state.populationPersons ?? (year === 2022 ? state.population2022Persons : null))} persons (${year})`,
    );
    line(
      `2011 Census population (not a same-year denominator): ${formatMetric(state.population2011)}`,
    );
    line(`Quality limitations: ${state.quality.join(", ")}`);
  }
  const pages = pdf.getNumberOfPages();
  for (let page = 1; page <= pages; page++) {
    pdf.setPage(page);
    pdf.setFontSize(8);
    pdf.setTextColor(100, 116, 139);
    pdf.text(`CrimeIntel historical evidence - Page ${page} of ${pages}`, 15, 287);
  }
  return pdf;
}
