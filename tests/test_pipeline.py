from pathlib import Path
import pandas as pd
from orthogait_qc.synthetic import generate_demo_data
from orthogait_qc.pipeline import AnalysisConfig, analyze_frames, save_results, score_gait

def test_score_gait_normative_high():
    row=pd.DataFrame({'visit_id':['V1'],'limb':['left'],'gait_speed_m_s':[1.15],'cadence_steps_min':[115],'stride_length_m':[1.0],'knee_flexion_peak_deg':[60],'ankle_dorsiflexion_peak_deg':[10],'pelvic_tilt_deg':[7],'step_width_m':[.10]})
    assert score_gait(row).loc[0,'mobility_score_proxy'] > 95

def test_demo_pipeline_outputs(tmp_path: Path):
    data=tmp_path/'data'; out=tmp_path/'results'; generate_demo_data(data,seed=123)
    res=analyze_frames(pd.read_csv(data/'patient_visits.csv'),pd.read_csv(data/'gait_metrics.csv'),pd.read_csv(data/'emg_summary.csv'),pd.read_csv(data/'interventions.csv'),pd.read_csv(data/'clinical_scores.csv'),pd.read_csv(data/'radiographic_measurements.csv'),AnalysisConfig())
    save_results(res,out)
    assert (out/'integrated_visit_summary.csv').exists()
    assert (out/'integrated_gait_emg_scatter.png').exists()
    assert res['patient_visits_qc']['patient_id'].nunique()==36
