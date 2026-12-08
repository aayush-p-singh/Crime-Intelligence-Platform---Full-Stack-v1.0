"""No live voice or language-model calls: exercise actual timeout wrappers."""
import io
import sys
import types
import wave
import requests
import pytest
from werkzeug.datastructures import FileStorage
from api_errors import APIError
from services import voice
from services.crime_officer import sarvam_explanation
from phase3.tests.support import token


def test_optional_voice_disabled_for_authenticated_user(client):
    response = client.post('/api/voice/synthesize', headers={'Authorization':'Bearer '+token()}, json={'text':'Historical counts'})
    assert response.status_code == 503 and response.json['error']['code'] == 'VOICE_UNAVAILABLE'


def test_synthesis_timeout_is_sanitized(monkeypatch):
    monkeypatch.setenv('GNANI_API_KEY','test-only-voice-key')
    calls=[]
    def timeout(*args, **kwargs):
        calls.append(kwargs)
        raise requests.Timeout('provider private detail')
    monkeypatch.setattr(voice.requests,'post',timeout)
    with pytest.raises(APIError) as error: voice.synthesize('Historical registered crimes')
    assert error.value.status == 503 and 'private' not in error.value.message
    assert calls[0]['timeout'] == (3,15)


def test_transcription_timeout_cleans_actual_conversion_files(monkeypatch):
    monkeypatch.setenv('GNANI_API_KEY','test-only-voice-key')
    data=io.BytesIO()
    with wave.open(data,'wb') as wav:
        wav.setnchannels(1); wav.setsampwidth(2); wav.setframerate(16000); wav.writeframes(b'\x00\x00'*1600)
    data.seek(0)
    paths=[]
    def timeout(*args, **kwargs):
        from pathlib import Path
        paths.append(Path(kwargs['files']['audio_file'][1].name))
        assert paths[0].exists()
        raise requests.Timeout('provider private detail')
    monkeypatch.setattr(voice.requests,'post',timeout)
    with pytest.raises(APIError) as error: voice.transcribe(FileStorage(stream=data,filename='test.wav',content_type='audio/wav'))
    assert error.value.status == 503
    assert len(paths)==1 and not paths[0].parent.exists()


def test_sarvam_timeout_is_sanitized(monkeypatch):
    monkeypatch.setenv('SARVAM_API_KEY','test-only-language-key')
    def timeout(**kwargs): raise requests.Timeout('provider private detail')
    def client(**kwargs):
        assert kwargs['timeout'] == 8
        return types.SimpleNamespace(chat=types.SimpleNamespace(completions=timeout))
    monkeypatch.setitem(sys.modules,'sarvamai',types.SimpleNamespace(SarvamAI=client))
    with pytest.raises(APIError) as error: sarvam_explanation([{'role':'user','content':'Explain supplied historical evidence'}])
    assert error.value.status == 503 and 'private' not in error.value.message
