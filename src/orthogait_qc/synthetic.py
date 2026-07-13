from pathlib import Path
import numpy as np
import pandas as pd

DIAGNOSES = ['cerebral_palsy_spastic_diplegia','cerebral_palsy_hemiplegia','spina_bifida','neuromuscular_disorder']
INTERVENTIONS = ['botulinum_toxin','orthosis_adjustment','soft_tissue_surgery','guided_growth_review']
MUSCLES = ['rectus_femoris','hamstrings','gastrocnemius','tibialis_anterior']

def generate_demo_data(output_dir: Path, seed: int = 20260713) -> None:
    rng=np.random.default_rng(seed); output_dir.mkdir(parents=True,exist_ok=True)
    visits=[]; gait=[]; emg=[]; interventions=[]; clinical=[]; radio=[]
    for i in range(1,37):
        pid=f'P{i:03d}'; diagnosis=DIAGNOSES[(i-1)%len(DIAGNOSES)]
        gmfcs=int(rng.choice([1,2,2,3,3,4])); age=float(rng.uniform(4,15)); sex=str(rng.choice(['F','M']))
        intervention=INTERVENTIONS[(i-1)%len(INTERVENTIONS)]
        response={'botulinum_toxin':0.12,'orthosis_adjustment':0.09,'soft_tissue_surgery':0.18,'guided_growth_review':0.05}[intervention]
        interventions.append({'patient_id':pid,'intervention_type':intervention,'intervention_month':2,'target':str(rng.choice(['hamstrings','gastrocnemius','hip_adductors','multi-level'])),'notes':'synthetic demonstration row'})
        impairment=0.16*gmfcs+rng.normal(0,0.035)
        for month in [0,6]:
            improved=response if month==6 else 0; group='followup' if month==6 else 'baseline'; vid=f'{pid}_M{month:02d}'
            visits.append({'patient_id':pid,'visit_id':vid,'group':group,'diagnosis':diagnosis,'gmfcs_level':gmfcs,'age_years':round(age+month/12,2),'sex':sex,'visit_month':month,'batch':str(rng.choice(['motion_lab_A','motion_lab_B','clinic_export_1']))})
            for limb in ['left','right']:
                gait.append({'visit_id':vid,'limb':limb,'gait_speed_m_s':max(.2,rng.normal(1.1-impairment+improved,.08)),'cadence_steps_min':rng.normal(112-5*gmfcs+8*improved,6),'stride_length_m':max(.28,rng.normal(.92-.1*gmfcs+.35*improved,.06)),'knee_flexion_peak_deg':rng.normal(60-4*gmfcs+18*improved,4.5),'ankle_dorsiflexion_peak_deg':rng.normal(10-3.3*gmfcs+12*improved,2.8),'pelvic_tilt_deg':rng.normal(8+2.2*gmfcs-7*improved,2.3),'step_width_m':max(.05,rng.normal(.11+.022*gmfcs-.03*improved,.015))})
                for m in MUSCLES:
                    emg.append({'visit_id':vid,'limb':limb,'muscle':m,'onset_percent':float(np.clip(rng.normal(12+5*MUSCLES.index(m),4),0,100)),'offset_percent':float(np.clip(rng.normal(48+6*MUSCLES.index(m),5),0,100)),'coactivation_index':max(0,rng.normal(.45+.12*gmfcs-.30*improved,.08)),'signal_quality':float(np.clip(rng.normal(.88,.07),0,1))})
            clinical.append({'visit_id':vid,'popliteal_angle_deg':max(0,rng.normal(52+5*gmfcs-20*improved,6)),'ankle_rom_deg':max(0,rng.normal(24-2.2*gmfcs+9*improved,3)),'modified_ashworth':float(np.clip(rng.normal(1.2+.45*gmfcs-1.4*improved,.35),0,4)),'prs_score':float(np.clip(rng.normal(7.8-.8*gmfcs+2.2*improved,.7),0,10)),'pain_score':float(np.clip(rng.normal(2.1+.45*gmfcs-1.2*improved,.7),0,10))})
            radio.append({'visit_id':vid,'migration_percentage':float(np.clip(rng.normal(22+3.5*gmfcs-3*improved,4.5),0,100)),'neck_shaft_angle_deg':rng.normal(147+2.4*gmfcs-3*improved,5),'acetabular_index_deg':rng.normal(22+1.5*gmfcs-2*improved,3)})
    pd.DataFrame(visits).to_csv(output_dir/'patient_visits.csv',index=False)
    pd.DataFrame(gait).to_csv(output_dir/'gait_metrics.csv',index=False)
    pd.DataFrame(emg).to_csv(output_dir/'emg_summary.csv',index=False)
    pd.DataFrame(interventions).to_csv(output_dir/'interventions.csv',index=False)
    pd.DataFrame(clinical).to_csv(output_dir/'clinical_scores.csv',index=False)
    pd.DataFrame(radio).to_csv(output_dir/'radiographic_measurements.csv',index=False)
