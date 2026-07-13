from pathlib import Path

def test_streamlit_controls():
    text=Path('streamlit_app.py').read_text(encoding='utf-8')
    assert 'Run orthopaedic gait QC analysis' in text
    assert '.file_uploader(' in text
    assert 'Download all result tables as ZIP' in text
    assert 'SRC_DIR' in text
