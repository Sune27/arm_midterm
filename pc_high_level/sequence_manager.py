"""
sequence_manager.py - Lop OOP quan ly kich ban Teach & Playback (JSON).
"""

import json
import os
import time

from config import SEQUENCES_FILE


class SequenceManager:
    """Doc, luu va chay cac chuoi buoc di chuyen trong sequences.json."""

    def __init__(self, filepath=SEQUENCES_FILE):
        self.filepath = filepath
        self.sequences = {}
        self.load()

    def load(self):
        """Nap danh sach kich ban tu file JSON."""
        if os.path.isfile(self.filepath):
            with open(self.filepath, "r", encoding="utf-8") as f:
                self.sequences = json.load(f)
        else:
            self.sequences = {"custom": []}

    def save(self):
        """Luu kich ban ra file JSON."""
        os.makedirs(os.path.dirname(self.filepath), exist_ok=True)
        with open(self.filepath, "w", encoding="utf-8") as f:
            json.dump(self.sequences, f, indent=2, ensure_ascii=False)

    def list_names(self):
        return list(self.sequences.keys())

    def get_steps(self, name):
        return self.sequences.get(name, [])

    def add_step(self, seq_name, angles, duration_ms=700, step_name="Buoc moi"):
        if seq_name not in self.sequences:
            self.sequences[seq_name] = []
        self.sequences[seq_name].append({
            "name": step_name,
            "angles": [round(float(a), 1) for a in angles],
            "duration_ms": int(duration_ms),
        })
        self.save()

    def clear_sequence(self, seq_name):
        self.sequences[seq_name] = []
        self.save()

    def run_sequence(self, seq_name, client, stop_flag=None):
        """Gui tuan tu tung buoc xuong ESP32."""
        steps = self.get_steps(seq_name)
        if not steps:
            print(f"[!] Kich ban '{seq_name}' dang trong.")
            return False

        print(f"[*] Dang chay kich ban '{seq_name}' ({len(steps)} buoc)...")
        for idx, step in enumerate(steps, start=1):
            if stop_flag and stop_flag():
                print("[!] Da dung kich ban giua chung.")
                return False
            angles = step["angles"]
            dur = step.get("duration_ms", 700)
            name = step.get("name", f"Buoc {idx}")
            print(f"    -> Buoc {idx}/{len(steps)}: {name} | {angles} ({dur} ms)")
            client.send_command("MOVE", angles=angles, duration_ms=dur)
            time.sleep(dur / 1000.0 + 0.15)
        print("[OK] Hoan thanh kich ban.")
        return True
