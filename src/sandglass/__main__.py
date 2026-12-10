import argparse
import json
import sys
from pathlib import Path

from .archive import upload
from .gateway import listener
from .service import ACTIONS, Counter
from .shelf import Refusal, integer, raw_json
from .trials import iterate, profile, verify_fragments


def cli_parser():
    parser = argparse.ArgumentParser(description='Sand painting tape and projection desk')
    parser.add_argument('--shelf', default='var/exhibit', help='persistent archive root')
    commands = parser.add_subparsers(dest='mode', required=True)
    probe = commands.add_parser('demo', help='run the first public exhibition')
    probe.add_argument('--tape', default='fixtures/intro.sa1')
    probe.add_argument('--block', type=int, default=3)
    tape = commands.add_parser('ingest', help='read a tape file in byte chunks')
    tape.add_argument('name')
    tape.add_argument('file')
    tape.add_argument('--block', type=int, default=16)
    use = commands.add_parser('at-desk', help='call the same commands exposed over HTTP')
    use.add_argument('action', choices=sorted(ACTIONS))
    use.add_argument('args', nargs='?', default='[]', help='JSON array, or @filename containing the array')
    bench = commands.add_parser('bench', help='timed streaming scan')
    bench.add_argument('--rounds', type=int, default=80)
    bench.add_argument('--strokes', type=int, default=31)
    fuzz = commands.add_parser('fuzz', help='check complete and invalid tapes over random splits')
    fuzz.add_argument('--trials', type=int, default=100)
    fuzz.add_argument('--seed', type=int, default=23)
    network = commands.add_parser('serve', help='start the exhibition HTTP service')
    network.add_argument('--host', default='127.0.0.1')
    network.add_argument('--port', type=int, default=19140)
    return parser


def cli():
    args = cli_parser().parse_args()
    try:
        if args.mode == 'bench':
            result = profile(integer(args.rounds, 1, 20000), integer(args.strokes, 1, 3000))
        elif args.mode == 'fuzz':
            result = verify_fragments(integer(args.trials, 1, 10000), args.seed)
        else:
            desk = Counter(args.shelf)
            if args.mode == 'demo':
                result = iterate(desk, args.tape, args.block)
            elif args.mode == 'ingest':
                result = desk.command('import', [upload(args.name, args.file, args.block)])
            elif args.mode == 'at-desk':
                incoming = Path(args.args[1:]).read_text('utf-8') if args.args.startswith('@') else args.args
                result = desk.command(args.action, json.loads(incoming))
            else:
                with listener(desk, args.host, args.port) as service:
                    try:
                        service.serve_forever()
                    except KeyboardInterrupt:
                        pass
                return 0
        print(raw_json(result).decode('utf-8'))
        return 0
    except (Refusal, OSError, ValueError) as exc:
        print(raw_json({'error': getattr(exc, 'code', 'input'), 'message': str(exc)}).decode('utf-8'), file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(cli())
