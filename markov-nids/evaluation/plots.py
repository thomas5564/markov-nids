"""Export a standalone F1 figure using macOS Swift Charts (no Python plot dependency)."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import tempfile


def render(results, output):
    report = json.loads((Path(results) / 'summary.json').read_text())
    records = report['results']
    evaluated = [r for r in records if r['status'] == 'evaluated']
    if not evaluated:
        raise ValueError('No evaluated conditions')
    conf = evaluated[0]['models']['baseline']['confusion']
    rows, positives = sum(conf.values()), conf['TP'] + conf['FN']
    scans = len(report['evaluation_manifest'].get('scan_metadata', []))
    skipped = [r for r in records if r['status'] == 'skipped']
    notes = [f"{r['fraction']*100:g}% skipped: zero selected rows." for r in skipped]
    notes += [f"{r['fraction']*100:g}% subset contains no scan-positive examples."
              for r in evaluated if r['fraction'] and r['class_counts']['1'] == 0]
    reanalysis = (Path(results) / 'reanalysis-context.json').exists()
    payload = dict(
        title='Network B detection after training and label repairs' if reanalysis else 'Cross-network detection on fresh Network B traffic',
        entries=[dict(fraction=r['fraction'], variant=v, f1=m['f1'])
                 for r in evaluated for v,m in r['models'].items()],
        subtitle=f'{rows} windows, including {positives} scan-positive windows across {scans} scans',
        footnote=' '.join(notes) + (' Existing capture reanalysis.' if reanalysis else ''))
    compiler = shutil.which('swiftc')
    if not compiler:
        raise RuntimeError('Figure export requires macOS Swift Charts and swiftc; use the supplied PDF/PNG elsewhere')
    output = Path(output).resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='nids-chart-') as tmp:
        tmp = Path(tmp)
        data, binary = tmp/'data.json', tmp/'chart'
        data.write_text(json.dumps(payload))
        subprocess.run([compiler, '-module-cache-path', '/tmp/nids-swift-module-cache',
                        '-parse-as-library', str(Path(__file__).with_name('plot_vm_results.swift')),
                        '-o', str(binary)], check=True)
        subprocess.run([str(binary), str(data), str(output)], check=True)
    if not output.with_suffix('.png').exists() or not output.with_suffix('.pdf').exists():
        raise RuntimeError('Chart renderer did not write both outputs')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--results', required=True)
    parser.add_argument('--output', required=True, help='Output stem for .png and .pdf')
    args = parser.parse_args()
    render(args.results, args.output)


if __name__ == '__main__':
    main()
