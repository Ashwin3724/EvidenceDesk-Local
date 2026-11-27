from app import config

def test_dotenv_and_environment_override(tmp_path,monkeypatch):
    monkeypatch.setattr(config,'ROOT',tmp_path)
    monkeypatch.delenv('ANSWER_PROVIDER',raising=False)
    monkeypatch.delenv('GEMINI_API_KEY',raising=False)
    (tmp_path/'.env').write_text('ANSWER_PROVIDER=gemini\nGEMINI_API_KEY=example\n')
    cfg=config.Settings.from_env()
    assert cfg.provider=='gemini' and cfg.gemini_key=='example'
    monkeypatch.setenv('ANSWER_PROVIDER','extractive')
    assert config.Settings.from_env().provider=='extractive'
