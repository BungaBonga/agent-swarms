"""Import this project's curated RIS and synthesis into an installed ResearcherOS project.

Uses the local ResearcherOS APIs at commit 2d8dd234. No live Zotero credentials
or network calls. Each invocation adds one new entry to Literature history.
"""
import argparse
import json
import shutil
from collections import defaultdict
from pathlib import Path

from koi.literature import cluster_orch as ros
from koi.literature.zotero import _item_to_paper

EXCERPTS = {
    'krapivsky2003': 'On finite-dimensional lattices, where a group is a contiguous cluster, the consensus time fluctuates strongly',
    'kao2014': 'a finite, and often small, group size maximizes decision accuracy',
    'winklmayr2020': 'stalemates improve collective accuracy by selectively filtering out incorrect decisions',
    'talamali2021': 'adaptation is better achieved if the robots have a shorter rather than longer communication range',
    'reina2024': 'a speed-accuracy trade-off regulated by the cognitive effort of individuals',
    'du2024': 'multiple language model instances propose and debate their individual responses',
    'smit2024': 'do not reliably outperform other proposed prompting strategies',
    'consensagent2025': 'agents reinforce each other’s responses instead of critically engaging with the debate',
}

GROUPS = {
    'Связи и локальное голосование': (
        'contacts', 'Состав соседей влияет на скорость согласования. Для E1 нужно удерживать число контактов постоянным.',
        'В этих работах меняются связи между участниками или правила обработки чужих ответов.'),
    'Общие сигналы и отбор решений': (
        'dependence', 'Отдельно измеряем эффект ошибочного общего сигнала и долю испытаний без ответа.',
        'Обе работы показывают, почему одной средней точности недостаточно для оценки коллективного выбора.'),
    'Дебаты языковых моделей': (
        'debate', 'При переносе результатов на языковые модели понадобится независимое голосование при том же бюджете.',
        'Агенты обмениваются текстовыми аргументами. В этой группе особенно важны ошибки, возникающие уже в ходе обсуждения.'),
}


def records(path):
    """Read the single-line RIS fields used in the supplied collection."""
    fields = defaultdict(list)
    for line in path.read_text(encoding='utf-8-sig').splitlines():
        if not line:
            continue
        tag = line[:2]
        if tag != 'ER':
            fields[tag].append(line[6:].strip())
            continue
        creators = []
        for name in fields['AU']:
            last, _, first = name.partition(', ')
            creators.append(dict(firstName=first, lastName=last, creatorType='author'))
        item = dict(itemType='journalArticle' if fields['TY'][0] == 'JOUR' else 'conferencePaper',
                    title=fields['TI'][0], creators=creators, date=fields['PY'][0],
                    url=fields['UR'][0], DOI=fields.get('DO', [''])[0])
        paper = _item_to_paper(item, user_id='')
        if not paper or not paper['arxiv_url'].startswith('https://'):
            raise ValueError(f"Invalid record {fields['ID']}")
        paper['source'] = 'offline_ris'
        yield fields['ID'][0], paper
        fields.clear()
    if fields:
        raise ValueError('Missing last RIS terminator')


def main(project, source):
    items = list(records(source / 'collection.ris'))
    notes = json.loads((source / 'paper_notes.json').read_text(encoding='utf-8'))
    by_key = {n['key']: n for n in notes}
    if len(items) != len(notes) or {k for k, _ in items} != set(by_key) or len(items) != len(by_key):
        raise ValueError('RIS and notes must have matching unique keys')
    text = (source / 'README.md').read_text(encoding='utf-8')
    question = text.split('**Исследовательский вопрос.** ', 1)[1].split('?')[0] + '?'
    text = text.replace('../PLAN.md', 'https://github.com/BungaBonga/agent-swarms/blob/main/PLAN.md')
    related = text.partition('## Методы для дерева исследования')[0].rstrip() + '\n'
    findings = []
    for key, paper in items:
        n = by_key[key]
        if n['title'] != paper['title'] or int(n['year']) != int(paper['year']):
            raise ValueError('Citation mismatch for ' + key)
        findings.append(dict(title=n['title'], authors=paper['authors'], year=n['year'], url=n['url'],
                             doi=n['doi'], cluster_key=GROUPS[n['cluster']][0], cluster_label=n['cluster'],
                             tldr=n['summary'], query_answer=n['summary'] + ' ' + n['limitation'],
                             quotes=[dict(text=EXCERPTS[key], why=n['summary'])]))
    clusters = [dict(key=key, label=label, answer=answer, rationale=why,
                     paper_titles=[n['title'] for n in notes if n['cluster'] == label])
                for label, (key, answer, why) in GROUPS.items()]
    run = ros.stage_literature_cluster(project, question=question, selected_results=[p for _, p in items])
    dest = ros.literature_dir(project) / run['run_id']
    meta = {k: run[k] for k in ('run_id', 'query_hash', 'question', 'created_at', 'count', 'path')}
    meta.update(status='ready', cluster_backend='Codex · offline RIS')
    for filename in ('collection.ris', 'library.bib', 'paper_notes.json'):
        shutil.copyfile(source / filename, dest / filename)
    (dest / 'PROMPT.md').write_text(
        '# Импорт тематического обзора\n\n' + question + '\n\n'
        'Разделить работы на тематические группы, выявить применимые методы и указать ограничения переноса. '
        'Обзор подготовлен в Codex и импортирован в ResearcherOS из локальных файлов. '
        'Библиографические записи RIS обработаны локальным преобразователем модуля Zotero. '
        'К личной библиотеке Zotero не подключались.\n', encoding='utf-8')
    (dest / 'related_work.md').write_text(related, encoding='utf-8')
    (dest / 'report.md').write_text(text, encoding='utf-8')
    ros._write_json(dest / 'index.json', dict(meta, project_id=project, clusters=clusters, papers=findings,
                                               report_markdown_path='report.md', related_work_path='related_work.md'))
    ros._upsert_history_row(project, dict(meta, report_markdown=meta['path'] + '/report.md'))
    loaded = ros.load_literature_run(project, run['run_id'])
    sizes = [len(c['papers']) for c in loaded['clusters']]
    if (loaded['status'] != 'ready' or len(loaded['papers']) != len(items)
            or sum(sizes) != len(items) or not all(sizes) or loaded['count'] != len(items)):
        raise ValueError('ResearcherOS failed to read back the review')
    print(f"{dest}: ready, {loaded['count']} papers, cluster sizes {sizes}")


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('project')
    parser.add_argument('source', type=Path)
    args = parser.parse_args()
    main(args.project, args.source)
