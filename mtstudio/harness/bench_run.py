"""Run the MT knowledge benchmark from the command line.

    python -m mtstudio.harness.bench_run                                  # every case against the rules-only lookup answerer
    python -m mtstudio.harness.bench_run --sample 4                       # all written cases, and at most 4 generated of each kind
    python -m mtstudio.harness.bench_run --answerer model --model llama3.1:8b --sample 4      # the model with the tools alone
    python -m mtstudio.harness.bench_run --answerer hybrid --model llama3.1:8b --sample 4     # the lookup first, then the model
    python -m mtstudio.harness.bench_run --answerer help                                      # Oscar's old FAQ search, for comparison
    python -m mtstudio.harness.bench_run --json out.json                  # also write the full report, failures included
    python -m mtstudio.harness.bench_run --app --answerer help           # questions about the app (buttons, settings, keys), made from the feature registry
    python -m mtstudio.harness.bench_run --documents --answerer scripted  # the cases about the library's tables, with a scripted careful model (no model needed)
    python -m mtstudio.harness.bench_run --documents --answerer model --model llama3.1:8b --sample 4   # the same cases with a real model

The model answerer talks to the Ollama machine chosen in Preferences (or --base-url); the address must be this PC or a private
network. Any object with `name` and `answer(question)` can be added to `make_answerer`.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from mtstudio.harness import answerers, bench_app, bench_cases, benchmark, model_answerer, tools

REPO = Path(__file__).resolve().parents[2]


def make_answerer(kind: str, context: tools.ToolContext, args, cases=()):
    if kind == 'scripted':
        return model_answerer.ModelAnswerer(context, bench_cases.ScriptedClient(list(cases)), workspace='documents' if args.documents else None)
    if kind == 'lookup':
        return answerers.LookupAnswerer(context)
    if kind == 'help':
        return answerers.HelpAnswerer(context.root)
    from mtstudio.studio.chat.service import ModelConfig
    config = ModelConfig.load(context.root)
    model, base = args.model or config.model, args.base_url or config.base_url or 'http://127.0.0.1:11434'
    if not model:
        raise SystemExit('No model chosen: pass --model, or choose one in Preferences.')
    client = model_answerer.OllamaClient(base, model, think=args.think)
    options = {'workspace': 'documents'} if args.documents else {}   # the document cases are asked as the Documents workspace asks them
    return model_answerer.HybridAnswerer(context, client, **options) if kind == 'hybrid' else model_answerer.ModelAnswerer(context, client, **options)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('--root', default=str(REPO / 'model_library'), help='the library root')
    parser.add_argument('--answerer', choices=['lookup', 'help', 'model', 'hybrid', 'scripted'], default='lookup')
    parser.add_argument('--model', default='', help='the Ollama model (default: the one chosen in Preferences)')
    parser.add_argument('--base-url', default='', help='the Ollama address (default: the one chosen in Preferences)')
    parser.add_argument('--think', action='store_true', help='let a thinking model think (slower)')
    parser.add_argument('--sample', type=int, default=0, help='all written cases, and at most this many generated cases of each kind')
    parser.add_argument('--seed', type=int, default=0)
    parser.add_argument('--documents', action='store_true', help='ask about the tables of the documents in the library instead of the MT classes')
    parser.add_argument('--app', action='store_true', help='ask about the app itself (ribbon, settings, behaviours, open gaps), from the feature registry')
    parser.add_argument('--json', default='', help='write the full report here')
    args = parser.parse_args(argv)
    context = tools.ToolContext(args.root)
    generated, written = (bench_app.generate(seed=args.seed), []) if args.app else (bench_cases.documents(args.root, seed=args.seed), []) if args.documents else (bench_cases.generate(context.get('library'), seed=args.seed), bench_cases.written())
    cases = (benchmark.sample(generated, args.sample, args.seed) if args.sample else generated) + written
    report = benchmark.run(cases, make_answerer(args.answerer, context, args, cases), {'tools': context}, limit_failures=500)
    print(benchmark.format_report(report))
    if args.json:
        Path(args.json).write_text(json.dumps(report, indent=2), encoding='utf-8')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
