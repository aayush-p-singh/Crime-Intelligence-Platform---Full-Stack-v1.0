"""Separate source-byte revisions from statistical corrections; never auto-promote."""
from recovery.assets import content_hash


def compare_normalized(previous, candidate):
    def values(bundle):
        result = {}
        for source, table in bundle.items():
            if source == 'national':
                for row in table:
                    for metric, value in row.items():
                        if metric != 'year': result[(source, str(row['year']), metric)] = value
                continue
            for row in table['rows']:
                for col, value in enumerate(row['values']):
                    result[(source, row['jurisdictionId'], str(col))] = value
        return result
    before, after = values(previous), values(candidate)
    changes = [{'sourceId': k[0], 'jurisdictionOrYear': k[1], 'column': k[2],
                'previous': before.get(k), 'candidate': after.get(k)}
               for k in sorted(set(before) | set(after)) if before.get(k) != after.get(k)]
    return {'previousStatisticalSha256': content_hash(sorted(before.items())),
            'candidateStatisticalSha256': content_hash(sorted(after.items())),
            'statisticalChange': bool(changes), 'changedCells': changes,
            'sourceOrExtractionChanged': content_hash(previous) != content_hash(candidate),
            'publicationPolicy': 'Explicit reviewed revision required. Differing bytes alone never prove changed crime statistics. Conflicts are quarantined and the accepted graph is preserved.'}
