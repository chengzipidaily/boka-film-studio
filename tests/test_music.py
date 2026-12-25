import copy
import importlib.util
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path
from unittest.mock import Mock, patch

spec = importlib.util.spec_from_file_location('boka_music', Path(__file__).parents[1] / 'scripts/boka_film.py')
boka = importlib.util.module_from_spec(spec)
spec.loader.exec_module(boka)


def payload(cover=False):
    kind = 'music_upload_cover' if cover else 'music'
    params = dict(model_name='Suno', model_version='V6', custom_mode=cover,
                  instrumental=not cover, prompt='[Verse]\n清晨的风轻轻吹过\n带走昨日的寂寞' if cover else '轻松舒缓的钢琴曲，适合清晨阅读')
    if cover:
        params.update(upload_url='https://example.com/input.mp3', style='Acoustic pop, warm female vocals',
                      title='清晨', vocal_gender='f', audio_weight=0.65)
    return dict(provider='suno', type=kind, **{kind: params})


class MusicTests(unittest.TestCase):
    def invoke(self, body, *args):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'music.json'
            path.write_text(json.dumps(body, ensure_ascii=False))
            return boka.main(['create-music', '--payload', str(path), *args])

    def test_music_models_route_and_response(self):
        response = {'code': 200, 'data': [{'model_name': 'Suno', 'model_version': 'V6'}]}
        with patch.dict(boka.os.environ, {}, clear=True), patch.object(boka, 'request', return_value=response) as req, redirect_stdout(io.StringIO()) as out:
            self.assertEqual(boka.main(['models', '--kind', 'music']), 0)
        req.assert_called_once_with('GET', '/models/music')
        self.assertEqual(json.loads(out.getvalue()), response)

    def test_empty_optional_user_env_does_not_block_model_query(self):
        with patch.dict(boka.os.environ, {'BOKA_USER_ID': ''}), patch.object(boka, 'request', return_value={'code': 200}) as req, redirect_stdout(io.StringIO()):
            self.assertEqual(boka.main(['models', '--kind', 'music']), 0)
        req.assert_called_once_with('GET', '/models/music')

    def test_music_models_ignore_legacy_user_id(self):
        with patch.dict(boka.os.environ, {'BOKA_USER_ID': 'my-user'}), patch.object(boka, 'request', return_value={'code': 200}) as req, redirect_stdout(io.StringIO()):
            self.assertEqual(boka.main(['models', '--kind', 'music']), 0)
        req.assert_called_once_with('GET', '/models/music')

    def test_both_modes_submit_without_id_and_preserve_payload(self):
        for cover in (False, True):
            body = payload(cover)
            self.assertNotIn('id', body)
            response = {'code': 200, 'data': {'unknown_shape': 'preserve'}}
            with self.subTest(cover=cover), patch.dict(boka.os.environ, {'BOKA_USER_ID': 'env-user'}), patch.object(boka, 'request', return_value=response) as req, redirect_stdout(io.StringIO()) as out:
                self.assertEqual(self.invoke(body), 0)
            req.assert_called_once_with('POST', '/music', body)
            self.assertEqual(json.loads(out.getvalue()), response)

    def test_dry_run_needs_no_credentials_and_preserves_lyrics(self):
        body = payload(True)
        with patch.dict(boka.os.environ, {}, clear=True), patch.object(boka, 'request') as req, redirect_stdout(io.StringIO()) as out:
            self.assertEqual(self.invoke(body, '--dry-run'), 0)
        req.assert_not_called()
        result = json.loads(out.getvalue())
        self.assertEqual(result['url'], 'https://api.bonanai.com/api/film/v1/film/music')
        self.assertEqual(result['payload'], body)
        self.assertEqual(result['headers'], {})

    def test_missing_user_id_does_not_block_submission(self):
        with patch.dict(boka.os.environ, {}, clear=True), patch.object(boka, 'request', return_value={'code': 200}) as req, redirect_stdout(io.StringIO()):
            self.assertEqual(self.invoke(payload()), 0)
        req.assert_called_once_with('POST', '/music', payload())

    def test_invalid_shapes_block_requests(self):
        cases = [[], {}, dict(payload(), type='video'), dict(payload(), music_upload_cover={})]
        for field, value in [('model_name', ''), ('custom_mode', 'true'), ('instrumental', 1),
                             ('prompt', []), ('audio_weight', float('nan')), ('audio_weight', True)]:
            item = payload(); item['music'][field] = value; cases.append(item)
        item = payload(True); item['music_upload_cover']['upload_url'] = '/local.mp3'; cases.append(item)
        for item in cases:
            with self.subTest(item=item), patch.object(boka, 'request') as req, redirect_stderr(io.StringIO()):
                self.assertEqual(self.invoke(item), 1)
            req.assert_not_called()

    def test_additional_model_parameters_preserved(self):
        body = payload(); body['music']['custom_extra'] = {'keep': 1}
        original = copy.deepcopy(body)
        boka.validate_music_payload(body)
        self.assertEqual(body, original)

    def test_music_transport_leaves_user_header_to_gateway(self):
        for cover in (False, True):
            opener = Mock(); opener.open.return_value = io.BytesIO(b'{"code":200,"data":{}}')
            with self.subTest(cover=cover), patch.dict(boka.os.environ, {'BOKA_API_KEY': 'fake-api-key', 'BOKA_USER_ID': 'env-user'}), patch.object(boka, 'build_opener', return_value=opener), redirect_stdout(io.StringIO()):
                self.assertEqual(self.invoke(payload(cover)), 0)
            req = opener.open.call_args.args[0]
            self.assertEqual(req.full_url, 'https://api.bonanai.com/api/film/v1/film/music')
            self.assertEqual(req.method, 'POST')
            self.assertEqual(req.get_header('Authorization'), 'Bearer fake-api-key')
            self.assertEqual(req.get_header('Clientid'), boka.CLIENT_ID)
            self.assertIsNone(req.get_header('X-user-id'))
            self.assertEqual(json.loads(req.data), payload(cover))
            self.assertNotIn('id', json.loads(req.data))
            opener.open.assert_called_once()

    def test_music_models_transport_ignores_legacy_user_env(self):
        opener = Mock(); opener.open.return_value = io.BytesIO(b'{"code":200}')
        with patch.dict(boka.os.environ, {'BOKA_API_KEY': 'fake-api-key', 'BOKA_USER_ID': 'env-user'}), patch.object(boka, 'build_opener', return_value=opener), redirect_stdout(io.StringIO()):
            self.assertEqual(boka.main(['models', '--kind', 'music']), 0)
        req = opener.open.call_args.args[0]
        self.assertIsNone(req.get_header('X-user-id'))
        self.assertEqual(req.get_header('Authorization'), 'Bearer fake-api-key')
        self.assertEqual(req.get_header('Clientid'), boka.CLIENT_ID)
        self.assertTrue(req.full_url.endswith('/models/music'))

    def test_dry_run_ignores_legacy_user_env(self):
        with patch.dict(boka.os.environ, {'BOKA_USER_ID': 'env-user'}), patch.object(boka, 'request') as req, redirect_stdout(io.StringIO()) as out:
            self.assertEqual(self.invoke(payload(), '--dry-run'), 0)
        req.assert_not_called()
        self.assertEqual(json.loads(out.getvalue())['headers'], {})

    def test_explicit_user_id_option_is_rejected_before_request(self):
        for args in (['models', '--kind', 'music'], ['create-music', '--payload', 'unused.json']):
            with self.subTest(args=args), patch.object(boka, 'request') as req, redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as error:
                boka.main([*args, '--user-id', 'explicit-user'])
            self.assertEqual(error.exception.code, 2)
            req.assert_not_called()

    def test_image_models_ignore_legacy_user_env(self):
        opener = Mock(); opener.open.return_value = io.BytesIO(b'{"code":200}')
        with patch.dict(boka.os.environ, {'BOKA_API_KEY': 'fake-api-key', 'BOKA_USER_ID': 'env-user'}), patch.object(boka, 'build_opener', return_value=opener), redirect_stdout(io.StringIO()):
            self.assertEqual(boka.main(['models', '--kind', 'image']), 0)
        req = opener.open.call_args.args[0]
        self.assertIsNone(req.get_header('X-user-id'))
        self.assertTrue(req.full_url.endswith('/image/models'))

    def test_music_submission_still_requires_api_key(self):
        with patch.dict(boka.os.environ, {}, clear=True), patch.object(boka, 'build_opener') as transport, redirect_stderr(io.StringIO()):
            self.assertEqual(self.invoke(payload()), 1)
        transport.assert_not_called()


    def test_model_query_routes_and_headers(self):
        env = {'BOKA_API_KEY': 'fake-api-key', 'BOKA_USER_ID': 'env-user'}
        for kind in ('image', 'video', 'audio', 'music'):
            with self.subTest(kind=kind), patch.dict(boka.os.environ, env), \
                    patch.object(boka, 'build_opener') as build, redirect_stdout(io.StringIO()) as out:
                integration = kind in ('image', 'video')
                response = {'code': 200, 'data': {'models': []} if integration else []}
                opener = build.return_value
                opener.open.return_value = io.BytesIO(json.dumps(response).encode())
                self.assertEqual(boka.main(['models', '--kind', kind]), 0)
                self.assertEqual(json.loads(out.getvalue()), response)
                opener.open.assert_called_once()
                req = opener.open.call_args.args[0]
                self.assertEqual(req.method, 'GET')
                self.assertIsNone(req.data)
                self.assertEqual(req.get_header('Authorization'), 'Bearer fake-api-key')
                self.assertEqual(req.get_header('Clientid'), boka.CLIENT_ID)
                self.assertIsNone(req.get_header('X-user-id'))
                if integration:
                    self.assertEqual(req.full_url, f'https://api.bonanai.com/api/integration/api/v2/{kind}/models')
                    self.assertEqual(req.get_header('Referer'), 'https://boka.bonanai.com/')
                    self.assertEqual(req.get_header('Accept-language'), 'zh_CN')
                    self.assertEqual(req.get_header('Content-language'), 'zh_CN')
                else:
                    self.assertEqual(req.full_url, 'https://api.bonanai.com/api/film/v1/film/models/' + kind)
                    self.assertIsNone(req.get_header('Referer'))
                    self.assertIsNone(req.get_header('Accept-language'))
                    self.assertIsNone(req.get_header('Content-language'))



if __name__ == '__main__':
    unittest.main()
