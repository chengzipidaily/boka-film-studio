import copy
import importlib.util
import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import Mock, patch


spec = importlib.util.spec_from_file_location(
    'boka_tts', Path(__file__).parents[1] / 'scripts/boka_film.py')
boka = importlib.util.module_from_spec(spec)
spec.loader.exec_module(boka)


def payload():
    return {
        'model_name': 'MiniMax',
        'model_version': 'speech-2.8-hd',
        'provider': 'MiniMax',
        'text': '清晨的阳光穿过树林。',
        'voice_id': 'voice-1',
        'voice_name': '旁白',
        'project_id': 'project-1',
        'speed': 1,
        'pitch': 0,
        'vol': 1,
        'emotion': 'calm',
    }


class TtsTests(unittest.TestCase):
    def invoke(self, body, *options):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'tts.json'
            path.write_text(json.dumps(body, ensure_ascii=False))
            return boka.main(['create-audio', '--payload', str(path), *options])

    def test_submission_uses_audio_route_and_preserves_payload(self):
        body = payload()
        response = {'code': 200, 'data': {'id': 'audio-task-1', 'status': 1}}
        with patch.object(boka, 'request', return_value=response) as request, \
                redirect_stdout(io.StringIO()) as out:
            self.assertEqual(self.invoke(body), 0)
        request.assert_called_once_with('POST', '/audio', body)
        self.assertEqual(json.loads(out.getvalue()), response)

    def test_dry_run_needs_no_credentials(self):
        body = payload()
        with patch.dict(boka.os.environ, {}, clear=True), patch.object(
                boka, 'request') as request, redirect_stdout(io.StringIO()) as out:
            self.assertEqual(self.invoke(body, '--dry-run'), 0)
        request.assert_not_called()
        self.assertEqual(json.loads(out.getvalue()), {
            'method': 'POST', 'url': boka.BASE + '/audio', 'payload': body})

    def test_optional_fields_may_be_omitted_and_unknown_fields_are_preserved(self):
        body = {'model_name': 'MiniMax', 'model_version': 'speech-2.8-turbo',
                'provider': 'MiniMax', 'text': '测试', 'model_option': {'keep': True}}
        before = copy.deepcopy(body)
        boka.validate_audio_payload(body)
        self.assertEqual(body, before)

    def test_frontend_parameter_boundaries_are_valid(self):
        for field, values in [('speed', (0.5, 2)), ('pitch', (-12, 12)), ('vol', (0, 10))]:
            for value in values:
                with self.subTest(field=field, value=value):
                    body = payload()
                    body[field] = value
                    boka.validate_audio_payload(body)
        for emotion in ('happy', 'sad', 'angry', 'fearful', 'disgusted',
                        'surprised', 'calm', 'fluent'):
            with self.subTest(emotion=emotion):
                body = payload()
                body['emotion'] = emotion
                boka.validate_audio_payload(body)

    def test_invalid_payloads_do_not_submit(self):
        cases = [[], {}, dict(payload(), text=''), dict(payload(), text='x' * 50001),
                 dict(payload(), voice_id=''), dict(payload(), project_id=123),
                 dict(payload(), speed=0.49), dict(payload(), speed=True),
                 dict(payload(), pitch=13), dict(payload(), vol=-1),
                 dict(payload(), emotion='smart')]
        for body in cases:
            with self.subTest(body=body), patch.object(boka, 'request') as request, \
                    redirect_stderr(io.StringIO()):
                self.assertEqual(self.invoke(body), 1)
            request.assert_not_called()

    def test_transport_uses_auth_but_omits_gateway_user_header(self):
        opener = Mock()
        opener.open.return_value = io.BytesIO(b'{"code":200,"data":{"id":"task-1"}}')
        with patch.dict(boka.os.environ, {'BOKA_API_KEY': 'fake-key',
                                          'BOKA_USER_ID': 'legacy-user'}), \
                patch.object(boka, 'build_opener', return_value=opener), \
                redirect_stdout(io.StringIO()):
            self.assertEqual(self.invoke(payload()), 0)
        request = opener.open.call_args.args[0]
        self.assertEqual(request.full_url, boka.BASE + '/audio')
        self.assertEqual(request.get_header('Authorization'), 'Bearer fake-key')
        self.assertEqual(request.get_header('Clientid'), boka.CLIENT_ID)
        self.assertNotIn('x-user-id', {key.lower() for key, _ in request.header_items()})
        self.assertEqual(json.loads(request.data), payload())


if __name__ == '__main__':
    unittest.main()
