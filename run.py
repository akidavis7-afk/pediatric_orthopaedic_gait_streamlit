import argparse
from pathlib import Path
from orthogait_qc.synthetic import generate_demo_data
from orthogait_qc.pipeline import run_from_paths

def main():
    p=argparse.ArgumentParser(description='Pediatric orthopaedic gait QC companion')
    s=p.add_subparsers(dest='command',required=True)
    g=s.add_parser('generate-demo'); g.add_argument('--output-dir',type=Path,default=Path('data'))
    d=s.add_parser('demo'); d.add_argument('--data-dir',type=Path,default=Path('data')); d.add_argument('--config',type=Path,default=Path('configs/demo.yaml')); d.add_argument('--output-dir',type=Path,default=Path('results/demo'))
    a=s.add_parser('analyze');
    for name in ['visits','gait','emg','interventions','clinical','radiographs','config']:
        a.add_argument('--'+name,type=Path,required=True)
    a.add_argument('--output-dir',type=Path,required=True)
    args=p.parse_args()
    if args.command=='generate-demo': generate_demo_data(args.output_dir); print(f'Synthetic demo data written to {args.output_dir}'); return
    if args.command=='demo':
        generate_demo_data(args.data_dir)
        run_from_paths(args.data_dir/'patient_visits.csv',args.data_dir/'gait_metrics.csv',args.data_dir/'emg_summary.csv',args.data_dir/'interventions.csv',args.data_dir/'clinical_scores.csv',args.data_dir/'radiographic_measurements.csv',args.config,args.output_dir)
        print(f'Demo complete: {args.output_dir}'); return
    run_from_paths(args.visits,args.gait,args.emg,args.interventions,args.clinical,args.radiographs,args.config,args.output_dir)
    print(f'Analysis complete: {args.output_dir}')
if __name__=='__main__': main()
