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
    'boka_voice', Path(__file__).parents[1] / 'scripts/boka_film.py')
boka = importlib.util.module_from_spec(spec)
spec.loader.exec_module(boka)


def design_payload():
    return {'prompt': '温暖自然的青年女声', 'previewText': '清晨的阳光穿过树林。'}


def clone_payload():
    return {'originVoice': 'https://example.com/sample.wav', 'model': 'speech-2.8-hd',
            'needNoiseReduction': False, 'needVolumeNormalization': False}


class VoiceTests(unittest.TestCase):
    def invoke(self, command, payload, *options):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'voice.json'
            path.write_text(json.dumps(payload, ensure_ascii=False))
            return boka.main([command, '--payload', str(path), *options])

    def test_design_and_clone_submit_to_voice_base(self):
        cases = [('voice-design', 'design', design_payload()),
                 ('voice-clone', 'clone', clone_payload())]
        for command, path, payload in cases:
            response = {'code': 200, 'data': {'id': 'voice-task-1', 'status': 1}}
            with self.subTest(command=command), patch.object(
                    boka, 'request', return_value=response) as request, redirect_stdout(io.StringIO()) as out:
                self.assertEqual(self.invoke(command, payload), 0)
            request.assert_called_once_with('POST', '/' + path, payload, api_root=boka.VOICE_BASE)
            self.assertEqual(json.loads(out.getvalue()), response)

    def test_dry_run_needs_no_credentials(self):
        for command, path, payload in [('voice-design', 'design', design_payload()),
                                       ('voice-clone', 'clone', clone_payload())]:
            with self.subTest(command=command), patch.dict(boka.os.environ, {}, clear=True), \
                    patch.object(boka, 'request') as request, redirect_stdout(io.StringIO()) as out:
                self.assertEqual(self.invoke(command, payload, '--dry-run'), 0)
            request.assert_not_called()
            self.assertEqual(json.loads(out.getvalue()), {
                'method': 'POST', 'url': boka.VOICE_BASE + '/' + path, 'payload': payload})

    def test_validation_preserves_supported_and_additional_fields(self):
        design = dict(design_payload(), customField={'keep': True})
        clone = dict(clone_payload(), text='试听文本', customField={'keep': True})
        for kind, payload in [('design', design), ('clone', clone)]:
            before = copy.deepcopy(payload)
            boka.validate_voice_payload(kind, payload)
            self.assertEqual(payload, before)

    def test_invalid_voice_payloads_do_not_submit(self):
        cases = [
            ('voice-design', []),
            ('voice-design', {'prompt': '', 'previewText': '文本'}),
            ('voice-design', {'prompt': '音色', 'previewText': 123}),
            ('voice-clone', dict(clone_payload(), originVoice='/local.wav')),
            ('voice-clone', dict(clone_payload(), model='')),
            ('voice-clone', dict(clone_payload(), needNoiseReduction='false')),
            ('voice-clone', dict(clone_payload(), needVolumeNormalization=0)),
            ('voice-clone', dict(clone_payload(), text=[])),
        ]
        for command, payload in cases:
            with self.subTest(command=command, payload=payload), patch.object(
                    boka, 'request') as request, redirect_stderr(io.StringIO()):
                self.assertEqual(self.invoke(command, payload), 1)
            request.assert_not_called()

    def test_voice_list_route_and_body(self):
        response = {'code': 200, 'data': {'voices': [], 'page': 2, 'pageSize': 50, 'total': 0}}
        with patch.object(boka, 'request', return_value=response) as request, \
                redirect_stdout(io.StringIO()) as out:
            result = boka.main(['list-voices', '--type', 'mine', '--page', '2',
                                '--page-size', '50', '--keyword', '旁白'])
        self.assertEqual(result, 0)
        request.assert_called_once_with('POST', '?page=2&pageSize=50',
                                        {'type': 'mine', 'keyword': '旁白'}, api_root=boka.VOICE_BASE)
        self.assertEqual(json.loads(out.getvalue()), response)

    def test_voice_list_dry_run(self):
        with patch.object(boka, 'request') as request, redirect_stdout(io.StringIO()) as out:
            self.assertEqual(boka.main(['list-voices', '--type', 'favorites', '--dry-run']), 0)
        request.assert_not_called()
        self.assertEqual(json.loads(out.getvalue()), {
            'method': 'POST', 'url': boka.VOICE_BASE + '?page=1&pageSize=20',
            'payload': {'type': 'favorites', 'keyword': ''}})

    def test_voice_transport_omits_gateway_user_header(self):
        opener = Mock()
        opener.open.return_value = io.BytesIO(b'{"code":200,"data":{"id":"task-1"}}')
        with patch.dict(boka.os.environ, {'BOKA_API_KEY': 'fake-key', 'BOKA_USER_ID': 'legacy'}), \
                patch.object(boka, 'build_opener', return_value=opener), redirect_stdout(io.StringIO()):
            self.assertEqual(self.invoke('voice-design', design_payload()), 0)
        request = opener.open.call_args.args[0]
        self.assertEqual(request.full_url, boka.VOICE_BASE + '/design')
        self.assertNotIn('x-user-id', {key.lower() for key, _ in request.header_items()})
        self.assertEqual(request.get_header('Authorization'), 'Bearer fake-key')
        self.assertEqual(request.get_header('Clientid'), boka.CLIENT_ID)

    def test_audio_models_and_voice_tasks_use_existing_routes(self):
        with patch.object(boka, 'request', return_value={'code': 200}) as request, \
                redirect_stdout(io.StringIO()):
            self.assertEqual(boka.main(['models', '--kind', 'audio']), 0)
        request.assert_called_once_with('GET', '/models/audio')
        with patch.object(boka, 'request', return_value={'code': 200}) as request, \
                redirect_stdout(io.StringIO()):
            self.assertEqual(boka.main(['query', '--task-id', 'voice/task?1']), 0)
        request.assert_called_once_with('GET', '/task/voice%2Ftask%3F1')


if __name__ == '__main__':
    unittest.main()
