"""Calibrated measurements from actual Blender renders and signal retention on restore."""
import unittest
from pathlib import Path
from PIL import Image
from fit_bollard import load,measure,score,REFERENCE
MEDIA=Path(__file__).resolve().parent/'evidence'/'V55'
class BollardTests(unittest.TestCase):
    def test_measure_known_dimensions(self):
        estimate=measure(load(MEDIA/'target.png'))
        for k in REFERENCE:self.assertLessEqual(abs(REFERENCE[k]-estimate[k]),2)
    def test_both_metrics_improve(self):
        ref=load(MEDIA/'target.png')
        start=score(ref,load(MEDIA/'start.png'))
        fitted=score(ref,load(MEDIA/'fitted.png'))
        for k in start:self.assertLess(fitted[k],start[k]/10)
    def test_noncalibrated_or_unreadable_refused(self):
        with self.assertRaises(ValueError):load(MEDIA/'capture.png')
        with self.assertRaises(ValueError):load(MEDIA/'initial.png')
        with self.assertRaises(ValueError):measure(Image.new('RGBA',(512,512)))
        with self.assertRaises(ValueError):measure(Image.new('RGBA',(512,512),'white'))
    def test_reversible_fixture(self):
        def rgb(label):
            with Image.open(MEDIA/(label+'.png')) as img:return img.convert('RGB').tobytes()
        self.assertNotEqual(rgb('capture'),rgb('change'))
        self.assertEqual(rgb('capture'),rgb('restore'))
