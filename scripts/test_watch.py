"""Offline fixtures for the media plugin's /watch caption, transcript and frame fixes."""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

WATCH = Path(__file__).resolve().parent.parent / 'plugins/media/skills/watch/scripts'
sys.path.insert(0, str(WATCH))

import download  # noqa: E402
import frames  # noqa: E402
import transcribe  # noqa: E402


class SelectCaptionTests(unittest.TestCase):
    def test_keeps_spoken_language_among_auto_dub_originals(self):
        info = {'extractor_key': 'Youtube', 'language': 'en-US',
                'automatic_captions': {k: [{}] for k in ('de', 'de-DE-orig', 'en', 'en-orig', 'fr-FR-orig')}}
        self.assertEqual(download.select_caption(info),
                         {'key': 'en-orig', 'language': 'en', 'kind': 'automatic', 'provenance': 'original'})

    def test_single_original_still_wins(self):
        info = {'extractor_key': 'Youtube', 'automatic_captions': {k: [{}] for k in ('en', 'ro-orig', 'ro')}}
        self.assertEqual(download.select_caption(info)['key'], 'ro-orig')
        self.assertEqual(download.select_caption(info, 'en')['provenance'], 'requested translation')


class RollingCaptionTests(unittest.TestCase):
    def parse(self, cues):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'captions.vtt'
            path.write_text('WEBVTT\n\n' + '\n'.join(f'{a} --> {b}\n{t}\n' for a, b, t in cues), encoding='utf-8')
            return transcribe.parse_vtt(str(path))

    def test_keeps_only_new_words_of_rolling_captions(self):
        segments = self.parse([
            ('00:00:00.000', '00:00:03.000', "Hi, I'm Adam Jacob, and I'm the CEO of"),
            ('00:00:03.000', '00:00:03.010', "Hi, I'm Adam Jacob, and I'm the CEO of\nSwamp Club."),
            ('00:00:03.010', '00:00:05.000', 'Swamp Club.'),
            ('00:00:05.000', '00:00:05.010', 'Swamp Club.\nIn a previous life, I was the CTO and'),
            ('00:00:05.010', '00:00:06.000', 'In a previous life, I was the CTO and'),
        ])
        self.assertEqual(segments, [
            {'start': 0.0, 'end': 3.0, 'text': "Hi, I'm Adam Jacob, and I'm the CEO of"},
            {'start': 3.0, 'end': 5.0, 'text': 'Swamp Club.'},
            {'start': 5.0, 'end': 6.0, 'text': 'In a previous life, I was the CTO and'},
        ])

    def test_keeps_genuine_repeats_and_gapped_cues(self):
        said = [{'start': 0, 'end': 1, 'text': 'I said no'}, {'start': 1, 'end': 2, 'text': 'no I did not'}]
        self.assertEqual([s['text'] for s in transcribe.trim_rolling(said)], ['I said no', 'no I did not'])
        later = [{'start': 0, 'end': 1, 'text': 'thank you all'}, {'start': 5, 'end': 6, 'text': 'thank you all'}]
        self.assertEqual(len(transcribe.trim_rolling(later)), 2)


class SceneFallbackTests(unittest.TestCase):
    def test_falls_back_to_uniform_when_dedup_leaves_too_few_shots(self):
        scene = [{'index': i, 'timestamp_seconds': float(i), 'path': f'f{i}', 'reason': 'scene-change'}
                 for i in range(10)]
        with mock.patch.object(frames, 'extract_scene_candidates', return_value=scene), \
                mock.patch.object(frames, 'dedupe_perceptual', side_effect=[(scene[:2], 8), ([], 0)]), \
                mock.patch.object(frames, 'extract', return_value=[{'index': 0, 'timestamp_seconds': 0.0,
                                                                    'path': 'u0', 'reason': 'uniform'}]):
            _, meta = frames.extract_scene_or_uniform('v.mp4', Path('out'), fps=1.0, target_frames=10)
        self.assertEqual((meta['engine'], meta['fallback']), ('uniform', True))

    def test_keeps_scene_frames_when_enough_survive(self):
        scene = [{'index': i, 'timestamp_seconds': float(i), 'path': f'f{i}', 'reason': 'scene-change'}
                 for i in range(12)]
        with mock.patch.object(frames, 'extract_scene_candidates', return_value=scene), \
                mock.patch.object(frames, '_even_sample', side_effect=lambda c, n: c[:n]), \
                mock.patch.object(frames, 'extract') as uniform:
            selected, meta = frames.extract_scene_or_uniform('v.mp4', Path('out'), fps=1.0, target_frames=10,
                                                             dedup=False)
        self.assertEqual((meta['engine'], len(selected)), ('scene', 12))
        uniform.assert_not_called()


if __name__ == '__main__':
    unittest.main()
