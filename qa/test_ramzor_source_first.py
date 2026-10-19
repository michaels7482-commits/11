#!/usr/bin/env python3
"""Regression canaries: any forbidden Ramzor mutation must FAIL."""
import copy
import importlib.util
import json
import struct
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("gate", ROOT/"ramzor_source_first_gate.py")
gate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gate)
CONTRACT=json.loads((ROOT/"ramzor_source_contract.json").read_text(encoding="utf-8"))

class P0SourceFirstCanaries(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        base=Path(self.temp.name)
        self.anchor=base/"anchor.png"
        self.photo=base/"photo.jpg"
        self.preview=base/"preview.png"
        self.anchor.write_bytes(b"anchor-placeholder")
        self.photo.write_bytes(b"photo-placeholder")
        self.png(1080,1920)
        self.h=patch.object(gate,"_sha256",side_effect=lambda path:
            gate.LOCKED_3D_SHA256 if Path(path)==self.anchor else gate.KNOWN_PHOTO_73_SHA256).start()
        self.addCleanup(patch.stopall)
    def png(self,w,h):
        self.preview.write_bytes(b"\x89PNG\r\n\x1a\n" +
                                 b"\x00\x00\x00\x0dIHDR" +
                                 struct.pack(">II",w,h)+b"\x08\x02\x00\x00\x00")
    def errors(self,data=None,release=False):
        return gate.check(data or CONTRACT,self.anchor,self.photo,self.preview,release)
    def test_candidate_render_allowed_not_final(self):
        self.assertEqual([],self.errors())
    def test_owner_gate_prevents_final_prematurely(self):
        s=" ".join(self.errors(release=True))
        for flag in ("photo selection","3D design","S22 tests"):
            self.assertIn(flag,s)
    def test_wrong_color_order_fails(self):
        x=copy.deepcopy(CONTRACT);x["traffic_light_order"]=["green","yellow","red"]
        self.assertTrue(self.errors(x))
    def test_missing_red_blue_chakalaka_fails(self):
        x=copy.deepcopy(CONTRACT);x["siren"]="absent"
        self.assertTrue(self.errors(x))
    def test_landscape_screen_fails(self):
        self.png(1920,1080)
        self.assertIn("Invalid portrait",str(self.errors()))
    def test_horizontal_metadata_fails(self):
        x=copy.deepcopy(CONTRACT);x["layout"]="landscape_16_9"
        self.assertTrue(self.errors(x))
    def test_fake_source_image_hash_fails(self):
        x=copy.deepcopy(CONTRACT);x["source_photo_sha256"]="00"*32
        self.assertTrue(self.errors(x))
    def test_source_visual_hash_fails(self):
        x=copy.deepcopy(CONTRACT);x["source_anchor_sha256"]="11"*32
        self.assertTrue(self.errors(x))
    def test_generating_new_scenery_fails(self):
        x=copy.deepcopy(CONTRACT);x["visual_method"]="imagegen_ai"
        self.assertTrue(self.errors(x))
    def test_wrong_product_name_fails(self):
        x=copy.deepcopy(CONTRACT);x["product"]="רמזור SOS"
        self.assertTrue(self.errors(x))
    def test_wrong_locale_fails(self):
        x=copy.deepcopy(CONTRACT);x["rtl"]=False
        self.assertTrue(self.errors(x))
    def test_missing_original_files_fails(self):
        self.anchor.unlink()
        self.assertTrue(self.errors())
    def test_corrupt_png_fails(self):
        self.preview.write_bytes(b"not image")
        self.assertTrue(self.errors())
    def test_no_safe_release_by_merely_forging_approval(self):
        x=copy.deepcopy(CONTRACT)
        x.update(current_photo_selection="OWNER_APPROVED",
                 current_design_selection="OWNER_APPROVED")
        self.assertTrue(self.errors(x,release=True))

if __name__=="__main__": unittest.main(verbosity=2)
