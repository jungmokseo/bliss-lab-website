"""Join publication lists to bilingual research briefs by DOI or an explicitly assigned brief slug, never by position."""
import re
from urllib.parse import unquote, urlsplit


def normalize_doi(value):
    """Accept a bare DOI or doi.org URL; leave non-DOI links unmatched."""
    value = (value or '').strip()
    if value.lower().startswith(('http://', 'https://')):
        parsed = urlsplit(value)
        if parsed.netloc.lower() not in ('doi.org', 'dx.doi.org'):
            return ''
        value = unquote(parsed.path.lstrip('/'))
    elif value.lower().startswith('doi:'):
        value = value[4:].strip()
    value = value.lower()
    return value if re.fullmatch(r'10\.\d{4,9}/\S+', value) else ''


def brief_slugs_by_number(publications, catalogue):
    """Return current display number -> slug after an unambiguous DOI match.

    Catalogue numbers may lag behind a reordered homepage. They are labels, not
    identity keys. A reviewed pre-DOI paper can explicitly name its matching bilingual brief.
    """
    by_doi, by_slug = {}, {}
    pre_doi = {}
    for entry in catalogue:
        doi, slug = normalize_doi(entry.get('doi')), entry.get('slug')
        if not slug:
            continue
        language = entry.get('language')
        if language not in ('en', 'ko'):
            raise ValueError(f'Catalogue DOI {doi}: expected language en or ko, got {language!r}')
        if not re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*', slug):
            raise ValueError(f'Catalogue DOI {doi}: invalid brief slug {slug!r}')
        previous_doi = by_slug.setdefault(slug, doi)
        if previous_doi != doi:
            raise ValueError(f'Catalogue slug {slug!r} is shared by DOI {previous_doi} and {doi}')
        if not doi:
            title = entry.get('title')
            if not title or entry.get('doi'):
                raise ValueError(f'Pre-DOI brief {slug}: expected article title and empty DOI')
            record = pre_doi.setdefault(slug, {'title': title, 'languages': set(), 'slug': slug})
            if record['title'] != title:
                raise ValueError(f'Pre-DOI brief {slug}: conflicting bilingual article titles')
        else:
            record = by_doi.setdefault(doi, {'slug': slug, 'languages': set()})
        if record['slug'] != slug:
            raise ValueError(f'Catalogue DOI {doi}: conflicting bilingual slugs {record["slug"]!r} and {slug!r}')
        if language in record['languages']:
            raise ValueError(f'Catalogue DOI {doi}: duplicate {language} entry')
        record['languages'].add(language)
    for doi, record in (*by_doi.items(), *pre_doi.items()):
        missing = {'en', 'ko'} - record['languages']
        if missing:
            raise ValueError(f'Catalogue DOI {doi}: missing brief language {", ".join(sorted(missing))}')

    result, seen_dois, seen_numbers, used_pre_doi = {}, {}, set(), set()
    for publication in publications:
        number = int(publication['number'])
        if number in seen_numbers:
            raise ValueError(f'Homepage publications: duplicate display number {number}')
        seen_numbers.add(number)
        doi = normalize_doi(publication.get('link'))
        if not doi:
            slug = publication.get('briefSlug')
            if slug:
                record = pre_doi.get(slug)
                if not record or record['title'] != publication.get('title') or slug in used_pre_doi:
                    raise ValueError(f'Publication #{number}: no unique matching pre-DOI brief for {slug!r}')
                used_pre_doi.add(slug)
                result[number] = slug
            continue
        if doi in seen_dois:
            raise ValueError(f'Homepage DOI {doi}: duplicate entries #{seen_dois[doi]} and #{number}')
        seen_dois[doi] = number
        if doi in by_doi:
            result[number] = by_doi[doi]['slug']
    return result
