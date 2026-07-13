from pathlib import Path
import sys
ROOT_DIR=Path(__file__).resolve().parent
SRC_DIR=ROOT_DIR/'src'
if SRC_DIR.exists() and str(SRC_DIR) not in sys.path: sys.path.insert(0,str(SRC_DIR))
from io import BytesIO
import zipfile
import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st
from orthogait_qc.pipeline import AnalysisConfig, analyze_frames
from orthogait_qc.synthetic import generate_demo_data
DATA_DIR=ROOT_DIR/'data'

def ensure_demo():
    if not (DATA_DIR/'patient_visits.csv').exists(): generate_demo_data(DATA_DIR)

def load_frames(use_demo,uploads):
    if use_demo:
        ensure_demo(); return tuple(pd.read_csv(DATA_DIR/name) for name in ['patient_visits.csv','gait_metrics.csv','emg_summary.csv','interventions.csv','clinical_scores.csv','radiographic_measurements.csv'])
    missing=[k for k,v in uploads.items() if v is None]
    if missing: raise ValueError('Upload all six CSV files: '+', '.join(missing))
    return tuple(pd.read_csv(uploads[k]) for k in ['visits','gait','emg','interventions','clinical','radiographs'])

def zip_results(results):
    b=BytesIO()
    with zipfile.ZipFile(b,'w',zipfile.ZIP_DEFLATED) as z:
        for k,v in results.items(): z.writestr(f'{k}.csv',v.to_csv(index=False))
    b.seek(0); return b.getvalue()

def bar(df,x,y,title):
    fig,ax=plt.subplots(figsize=(7,5)); ax.bar(df[x],df[y]); ax.set_title(title); ax.tick_params(axis='x',rotation=25); fig.tight_layout(); return fig

st.set_page_config(page_title='Pediatric orthopaedic gait QC companion',page_icon='🦴',layout='wide')
st.title('🦴 Pediatric orthopaedic gait QC companion')
st.caption('Synthetic-data demo for gait metrics, EMG summaries, intervention history, clinical scores, and radiographic measurements.')
st.info('Synthetic demonstration data only. Not clinical advice and not a reproduction of any internal hospital workflow.')
with st.sidebar:
    emg_quality=st.slider('EMG quality threshold',0.0,1.0,0.70,0.01)
    min_speed=st.slider('Clinically useful speed gain threshold (m/s)',0.01,0.30,0.10,0.01)

tabs=st.tabs(['1. Data','2. Run analysis','3. Gait QC','4. EMG / clinical','5. Intervention response','6. Integrated summary','About'])
with tabs[0]:
    source=st.radio('Data source',['Bundled synthetic demonstration','Upload six CSV files'],horizontal=True)
    use_demo=source.startswith('Bundled')
    uploads={k:None for k in ['visits','gait','emg','interventions','clinical','radiographs']}
    if use_demo:
        ensure_demo(); st.success('Synthetic demonstration data are ready.'); st.dataframe(pd.read_csv(DATA_DIR/'patient_visits.csv'),width='stretch',hide_index=True)
    else:
        c1,c2=st.columns(2)
        uploads['visits']=c1.file_uploader('patient_visits.csv',type='csv')
        uploads['gait']=c2.file_uploader('gait_metrics.csv',type='csv')
        uploads['emg']=c1.file_uploader('emg_summary.csv',type='csv')
        uploads['interventions']=c2.file_uploader('interventions.csv',type='csv')
        uploads['clinical']=c1.file_uploader('clinical_scores.csv',type='csv')
        uploads['radiographs']=c2.file_uploader('radiographic_measurements.csv',type='csv')
with tabs[1]:
    if st.button('Run orthopaedic gait QC analysis',type='primary',width='stretch'):
        try:
            st.session_state['results']=analyze_frames(*load_frames(use_demo,uploads),AnalysisConfig(float(emg_quality),float(min_speed)))
            st.success('Analysis completed.')
        except Exception as e: st.error(str(e))
    if 'results' in st.session_state:
        r=st.session_state['results']; c1,c2,c3,c4=st.columns(4)
        c1.metric('Patients',r['patient_visits_qc']['patient_id'].nunique()); c2.metric('Visits',r['patient_visits_qc']['visit_id'].nunique()); c3.metric('Gait limb rows',len(r['gait_scored'])); c4.metric('Paired changes',len(r['longitudinal_gait_change']))
with tabs[2]:
    if 'results' not in st.session_state: st.warning('Run the analysis first.')
    else:
        r=st.session_state['results']; fig=bar(r['integrated_visit_summary'].groupby('group',as_index=False)['mean_gait_speed_m_s'].mean(),'group','mean_gait_speed_m_s','Gait speed by visit group'); st.pyplot(fig,width='stretch'); plt.close(fig); st.dataframe(r['gait_visit_summary'],width='stretch',hide_index=True)
with tabs[3]:
    if 'results' not in st.session_state: st.warning('Run the analysis first.')
    else:
        r=st.session_state['results']; st.subheader('EMG visit summary'); st.dataframe(r['emg_visit_summary'],width='stretch',hide_index=True); st.subheader('Clinical / radiographic summary'); st.dataframe(r['clinical_radiographic_summary'],width='stretch',hide_index=True)
with tabs[4]:
    if 'results' not in st.session_state: st.warning('Run the analysis first.')
    else:
        r=st.session_state['results']; fig=bar(r['intervention_response_summary'],'intervention_type','mean_mobility_score_change','Intervention response summary'); st.pyplot(fig,width='stretch'); plt.close(fig); st.dataframe(r['intervention_response_summary'],width='stretch',hide_index=True)
with tabs[5]:
    if 'results' not in st.session_state: st.warning('Run the analysis first.')
    else:
        r=st.session_state['results']; iv=r['integrated_visit_summary']; fig,ax=plt.subplots(figsize=(8,5)); ax.scatter(iv['mean_gait_deviation_proxy'],iv['mean_coactivation_index'],s=20+iv['gmfcs_level']*25,alpha=.65); ax.set_xlabel('Gait deviation proxy'); ax.set_ylabel('Mean EMG coactivation'); ax.grid(alpha=.25); fig.tight_layout(); st.pyplot(fig,width='stretch'); plt.close(fig); st.dataframe(iv,width='stretch',hide_index=True); st.download_button('Download all result tables as ZIP',data=zip_results(r),file_name='pediatric_orthogait_qc_results.zip',mime='application/zip',width='stretch')
with tabs[6]:
    st.markdown('### Scope\nThis app integrates exported gait/clinical research tables. It does not process raw motion-capture files, raw EMG signals, imaging, or hospital records directly. The mobility score is a synthetic proxy and requires clinical validation before any real use.')
