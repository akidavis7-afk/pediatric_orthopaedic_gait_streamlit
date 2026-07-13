from dataclasses import dataclass
from pathlib import Path
import numpy as np
import pandas as pd
import yaml
import matplotlib.pyplot as plt
from scipy.stats import spearmanr

VISIT_COLS={'patient_id','visit_id','group','diagnosis','gmfcs_level','age_years','sex','visit_month','batch'}
GAIT_COLS={'visit_id','limb','gait_speed_m_s','cadence_steps_min','stride_length_m','knee_flexion_peak_deg','ankle_dorsiflexion_peak_deg','pelvic_tilt_deg','step_width_m'}
EMG_COLS={'visit_id','limb','muscle','onset_percent','offset_percent','coactivation_index','signal_quality'}
INT_COLS={'patient_id','intervention_type','intervention_month','target','notes'}
CLIN_COLS={'visit_id','popliteal_angle_deg','ankle_rom_deg','modified_ashworth','prs_score','pain_score'}
RAD_COLS={'visit_id','migration_percentage','neck_shaft_angle_deg','acetabular_index_deg'}

@dataclass(frozen=True)
class AnalysisConfig:
    emg_quality_threshold: float = 0.70
    min_speed_gain_m_s: float = 0.10

def load_config(path: Path) -> AnalysisConfig:
    raw=yaml.safe_load(path.read_text(encoding='utf-8')) if path.exists() else {}
    return AnalysisConfig(**(raw or {}))

def _require(df, cols, name):
    miss=sorted(cols-set(df.columns))
    if miss: raise ValueError(f'{name} missing required columns: {miss}')
    if df.empty: raise ValueError(f'{name} is empty')

def validate(visits,gait,emg,interventions,clinical,radio):
    _require(visits,VISIT_COLS,'patient_visits'); _require(gait,GAIT_COLS,'gait_metrics'); _require(emg,EMG_COLS,'emg_summary'); _require(interventions,INT_COLS,'interventions'); _require(clinical,CLIN_COLS,'clinical_scores'); _require(radio,RAD_COLS,'radiographic_measurements')
    visits=visits.copy(); gait=gait.copy(); emg=emg.copy(); interventions=interventions.copy(); clinical=clinical.copy(); radio=radio.copy()
    if visits['visit_id'].duplicated().any(): raise ValueError('visit_id must be unique in patient_visits')
    for c in ['gmfcs_level','age_years','visit_month']: visits[c]=pd.to_numeric(visits[c],errors='raise')
    if not visits['gmfcs_level'].between(1,5).all(): raise ValueError('gmfcs_level must be 1-5')
    for c in GAIT_COLS-{'visit_id','limb'}: gait[c]=pd.to_numeric(gait[c],errors='raise')
    for c in EMG_COLS-{'visit_id','limb','muscle'}: emg[c]=pd.to_numeric(emg[c],errors='raise')
    for c in CLIN_COLS-{'visit_id'}: clinical[c]=pd.to_numeric(clinical[c],errors='raise')
    for c in RAD_COLS-{'visit_id'}: radio[c]=pd.to_numeric(radio[c],errors='raise')
    if set(gait['visit_id'])-set(visits['visit_id']): raise ValueError('gait_metrics has unknown visit_id')
    if set(emg['visit_id'])-set(visits['visit_id']): raise ValueError('emg_summary has unknown visit_id')
    if set(clinical['visit_id'])-set(visits['visit_id']): raise ValueError('clinical_scores has unknown visit_id')
    if set(radio['visit_id'])-set(visits['visit_id']): raise ValueError('radiographic_measurements has unknown visit_id')
    if set(interventions['patient_id'])-set(visits['patient_id']): raise ValueError('interventions has unknown patient_id')
    return visits,gait,emg,interventions,clinical,radio

def score_gait(gait):
    frame=gait.copy()
    norms={'gait_speed_m_s':1.15,'cadence_steps_min':115,'stride_length_m':1.0,'knee_flexion_peak_deg':60,'ankle_dorsiflexion_peak_deg':10,'pelvic_tilt_deg':7,'step_width_m':.10}
    scales={'gait_speed_m_s':.25,'cadence_steps_min':18,'stride_length_m':.22,'knee_flexion_peak_deg':12,'ankle_dorsiflexion_peak_deg':9,'pelvic_tilt_deg':8,'step_width_m':.05}
    z=[]
    for c in norms:
        zc=f'{c}_z'; frame[zc]=(frame[c]-norms[c])/scales[c]; z.append(zc)
    frame['gait_deviation_proxy']=np.sqrt((frame[z]**2).mean(axis=1))
    frame['mobility_score_proxy']=(100-18*frame['gait_deviation_proxy']).clip(0,100)
    return frame

def analyze_frames(visits,gait,emg,interventions,clinical,radio,config: AnalysisConfig):
    visits,gait,emg,interventions,clinical,radio=validate(visits,gait,emg,interventions,clinical,radio)
    gait_scored=score_gait(gait)
    gait_visit=visits.merge(gait_scored.groupby('visit_id',as_index=False).agg(limbs=('limb','nunique'),mean_gait_speed_m_s=('gait_speed_m_s','mean'),mean_stride_length_m=('stride_length_m','mean'),mean_gait_deviation_proxy=('gait_deviation_proxy','mean'),mean_mobility_score_proxy=('mobility_score_proxy','mean')),on='visit_id',how='left')
    emg2=emg.copy(); emg2['emg_qc_pass']=emg2['signal_quality']>=config.emg_quality_threshold
    emg_visit=emg2[emg2['emg_qc_pass']].groupby('visit_id',as_index=False).agg(usable_channels=('muscle','count'),mean_coactivation_index=('coactivation_index','mean'),median_signal_quality=('signal_quality','median'))
    emg_muscle=emg2.merge(visits[['visit_id','group','diagnosis','gmfcs_level']],on='visit_id',how='left').groupby(['group','diagnosis','muscle'],as_index=False).agg(mean_coactivation_index=('coactivation_index','mean'),median_signal_quality=('signal_quality','median'))
    changes=[]
    for pid,grp in gait_visit.groupby('patient_id'):
        b=grp.loc[grp['visit_month']==grp['visit_month'].min()]; f=grp.loc[grp['visit_month']==grp['visit_month'].max()]
        if b.empty or f.empty or b['visit_month'].iloc[0]==f['visit_month'].iloc[0]: continue
        row={'patient_id':pid,'diagnosis':b['diagnosis'].iloc[0],'gmfcs_level':b['gmfcs_level'].iloc[0]}
        for c in ['mean_gait_speed_m_s','mean_stride_length_m','mean_gait_deviation_proxy','mean_mobility_score_proxy']:
            row[c+'_baseline']=float(b[c].iloc[0]); row[c+'_followup']=float(f[c].iloc[0]); row[c+'_change']=row[c+'_followup']-row[c+'_baseline']
        changes.append(row)
    longitudinal=pd.DataFrame(changes)
    intervention_response=longitudinal.merge(interventions,on='patient_id',how='left').groupby('intervention_type',as_index=False).agg(patients=('patient_id','nunique'),mean_speed_change=('mean_gait_speed_m_s_change','mean'),mean_mobility_score_change=('mean_mobility_score_proxy_change','mean'),mean_gait_deviation_change=('mean_gait_deviation_proxy_change','mean'))
    clinical_radiographic_summary=visits.merge(clinical,on='visit_id').merge(radio,on='visit_id').groupby(['group','gmfcs_level'],as_index=False).agg(visits=('visit_id','nunique'),mean_popliteal_angle_deg=('popliteal_angle_deg','mean'),mean_ankle_rom_deg=('ankle_rom_deg','mean'),mean_modified_ashworth=('modified_ashworth','mean'),mean_prs_score=('prs_score','mean'),mean_migration_percentage=('migration_percentage','mean'),mean_acetabular_index_deg=('acetabular_index_deg','mean'))
    integrated_visit=gait_visit.merge(emg_visit,on='visit_id',how='left').merge(clinical,on='visit_id',how='left').merge(radio,on='visit_id',how='left').sort_values(['patient_id','visit_month'])
    integrated_patient=longitudinal.merge(interventions,on='patient_id',how='left')
    integrated_patient['clinically_useful_speed_gain']=integrated_patient['mean_gait_speed_m_s_change']>=config.min_speed_gain_m_s
    pairs=[('mean_mobility_score_proxy','prs_score'),('mean_gait_deviation_proxy','modified_ashworth'),('mean_coactivation_index','mean_gait_deviation_proxy')]
    corr=[]
    for x,y in pairs:
        sub=integrated_visit[[x,y]].dropna(); rho,p=(np.nan,np.nan) if len(sub)<3 else spearmanr(sub[x],sub[y])
        corr.append({'comparison':f'{x}_vs_{y}','n':len(sub),'spearman_rho':rho,'p_value':p})
    return {'patient_visits_qc':visits,'gait_scored':gait_scored,'gait_visit_summary':gait_visit,'longitudinal_gait_change':longitudinal,'emg_visit_summary':emg_visit,'emg_muscle_summary':emg_muscle,'intervention_response_summary':intervention_response,'clinical_radiographic_summary':clinical_radiographic_summary,'integrated_visit_summary':integrated_visit,'integrated_patient_summary':integrated_patient,'metric_correlations':pd.DataFrame(corr)}

def _plot_bar(df,x,y,out,title):
    fig,ax=plt.subplots(figsize=(7,5)); ax.bar(df[x],df[y]); ax.set_title(title); ax.tick_params(axis='x',rotation=25); fig.tight_layout(); fig.savefig(out,dpi=180); plt.close(fig)

def save_results(results, output_dir: Path):
    output_dir.mkdir(parents=True,exist_ok=True)
    for k,v in results.items(): v.to_csv(output_dir/f'{k}.csv',index=False)
    iv=results['integrated_visit_summary']; ir=results['intervention_response_summary']; em=results['emg_muscle_summary']
    _plot_bar(iv.groupby('group',as_index=False)['mean_gait_speed_m_s'].mean(),'group','mean_gait_speed_m_s',output_dir/'gait_speed_by_group.png','Gait speed by group')
    _plot_bar(ir,'intervention_type','mean_mobility_score_change',output_dir/'intervention_response.png','Intervention response summary')
    _plot_bar(em.groupby('muscle',as_index=False)['mean_coactivation_index'].mean(),'muscle','mean_coactivation_index',output_dir/'emg_coactivation_by_muscle.png','EMG coactivation by muscle')
    fig,ax=plt.subplots(figsize=(8,5)); ax.scatter(iv['mean_gait_deviation_proxy'],iv['mean_coactivation_index'],s=20+iv['gmfcs_level']*25,alpha=.65); ax.set_xlabel('Gait deviation proxy'); ax.set_ylabel('Mean EMG coactivation'); ax.set_title('Integrated gait/EMG severity review'); ax.grid(alpha=.25); fig.tight_layout(); fig.savefig(output_dir/'integrated_gait_emg_scatter.png',dpi=180); plt.close(fig)
    report=['# Pediatric orthopaedic gait QC companion report','', 'Synthetic data only. Not clinical advice and not a reproduction of any internal hospital workflow.','',f"Patients: {results['patient_visits_qc']['patient_id'].nunique()}",f"Visits: {results['patient_visits_qc']['visit_id'].nunique()}",'','## Intervention response',results['intervention_response_summary'].to_markdown(index=False),'','## Metric correlations',results['metric_correlations'].to_markdown(index=False)]
    (output_dir/'report.md').write_text('\n'.join(report),encoding='utf-8')

def run_from_paths(visits_path,gait_path,emg_path,interventions_path,clinical_path,radio_path,config_path,output_dir):
    results=analyze_frames(pd.read_csv(visits_path),pd.read_csv(gait_path),pd.read_csv(emg_path),pd.read_csv(interventions_path),pd.read_csv(clinical_path),pd.read_csv(radio_path),load_config(config_path))
    save_results(results,output_dir)
