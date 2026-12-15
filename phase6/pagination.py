"""Revision-pinned keyset reads. Safety bounds raise; they never truncate totals."""
from phase4 import queries as q

CRIME_PAGE = '''MATCH (o:CrimeObservation {owner:$owner,revisionId:$revisionId}) WHERE o.id>$after
AND ($jurisdictionId IS NULL OR o.jurisdictionId=$jurisdictionId) AND ($year IS NULL OR o.referenceYear=$year)
AND ($category IS NULL OR o.categoryId=$category) AND ($metric IS NULL OR o.metricType=$metric)
WITH o ORDER BY o.id LIMIT $limit
''' + q.CRIME[:q.CRIME.index('RETURN properties(o)')] + 'RETURN properties(o) AS observation ORDER BY o.id LIMIT $limit'
POPULATION_PAGE = '''MATCH (o:PopulationObservation {owner:$owner,revisionId:$revisionId}) WHERE o.id>$after
AND ($jurisdictionId IS NULL OR o.jurisdictionId=$jurisdictionId) AND ($year IS NULL OR o.referenceYear=$year)
WITH o ORDER BY o.id LIMIT $limit
''' + q.POPULATION[:q.POPULATION.index('RETURN properties(o)')] + 'RETURN properties(o) AS observation ORDER BY o.id LIMIT $limit'
CRIME_COUNT = '''MATCH (o:CrimeObservation {owner:$owner,revisionId:$revisionId})
WHERE ($jurisdictionId IS NULL OR o.jurisdictionId=$jurisdictionId) AND ($year IS NULL OR o.referenceYear=$year)
AND ($category IS NULL OR o.categoryId=$category) AND ($metric IS NULL OR o.metricType=$metric) RETURN count(o) AS count'''
POPULATION_COUNT = '''MATCH (o:PopulationObservation {owner:$owner,revisionId:$revisionId})
WHERE ($jurisdictionId IS NULL OR o.jurisdictionId=$jurisdictionId) AND ($year IS NULL OR o.referenceYear=$year) RETURN count(o) AS count'''
CATEGORY_PAGE = 'MATCH (n:CrimeCategory {owner:$owner}) WHERE n.id>$after RETURN properties(n) AS item ORDER BY n.id LIMIT $limit'
REVISION_PAGE = 'MATCH (n:DatasetRevision {owner:$owner}) WHERE n.id>$after RETURN properties(n) AS item ORDER BY n.id LIMIT $limit'
SOURCE_PAGE = 'MATCH (r:DatasetRevision {id:$revisionId,owner:$owner})-[:BELONGS_TO_RELEASE]->(n:SourceRelease) WHERE n.id>$after RETURN properties(n) AS item ORDER BY n.id LIMIT $limit'
READ_QUERIES = frozenset((CRIME_PAGE,POPULATION_PAGE,CRIME_COUNT,POPULATION_COUNT,CATEGORY_PAGE,REVISION_PAGE,SOURCE_PAGE))
PAGE_SIZE = 256
MAX_OBSERVATIONS = 100000


def collection(reader, query, **params):
    result=[];after=''
    while True:
        rows=reader.run(query,after=after,limit=PAGE_SIZE,**params)
        for row in rows:
            item=row['item']
            if item['id']<=after:raise RuntimeError('Unstable metadata page')
            after=item['id'];result.append(item)
            if len(result)>10000:raise RuntimeError('Metadata resource budget exceeded; no truncated result returned')
        if len(rows)<PAGE_SIZE:return result


def pages(reader, query, **params):
    """Pin one immutable revision; an accepted-marker change cannot splice pages."""
    after = ''
    seen = 0
    while True:
        rows = reader.run(query, **params, after=after, limit=PAGE_SIZE)
        if len(rows) > PAGE_SIZE:
            raise RuntimeError('Oversized observation page')
        for row in rows:
            item = reader.valid_observation(row['observation'])
            if item['id'] <= after or item['revisionId'] != params['revisionId']:
                raise RuntimeError('Unstable or cross-revision observation page')
            after = item['id']
            seen += 1
            if seen > MAX_OBSERVATIONS:
                raise RuntimeError('Observation resource budget exceeded; no partial analytics returned')
            yield item
        if len(rows) < PAGE_SIZE:
            count=reader.run(CRIME_COUNT if query==CRIME_PAGE else POPULATION_COUNT,**params)
            if len(count)!=1 or count[0]['count']!=seen:
                raise RuntimeError('Observation coverage differs from pinned database snapshot')
            return
