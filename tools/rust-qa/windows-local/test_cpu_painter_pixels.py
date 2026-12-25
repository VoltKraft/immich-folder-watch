"""Controls for binding the ordinary WARP/GDI frame stream to the actual edited window."""
from pathlib import Path
import runpy
import unittest

pixels = runpy.run_path(str(Path(__file__).with_name("cpu_painter_pixels.py")))
ROOT = dict(pid=47, hwnd=500, tid=19, width=640, height=480)
SPANS = dict(before=[10, 25], after=[28, 47])
DEVICE = "GRAPHICS_ATTEMPT generation=1 policy=preferred\nGRAPHICS_READY generation=1\n" + pixels["WARP"]


def frame(seq, start):
    target = f"hwnd=500 tid=19 start={start} end={start+1} width=640 height=480"
    return (f"GDI_PRESENT frame={seq} {target} lines=480\n"
            f"CPU_FRAME seq={seq} pid=47 hwnd=500 tid=19 begin={start-2} rasterEnd={start-1} "
            f"{target.split(' ', 2)[2]} meshes=1 vertices=3 indices=3 sets=1 frees=0 lines=480 flushed=1")


CPU = "\n".join([DEVICE, pixels["measure"].MODE, frame(1, 15), frame(2, 36), "GDI_PRESENT_END frames=2 partial=0"])


class OrdinaryWindowsCpuPainter(unittest.TestCase):
    def test_each_edit_requires_a_complete_mesh_transfer_on_the_original_hwnd(self):
        self.assertEqual(pixels["routes"](CPU, "ordinary-cpu", ROOT, 1000, SPANS)["fullTransfersDuringEdits"],
                         {"before": 1, "after": 1})
        for source in (CPU.replace("pid=47", "pid=48"), CPU.replace("hwnd=500", "hwnd=589"),
                       CPU.replace("meshes=1 vertices=3 indices=3", "meshes=0 vertices=0 indices=0", 1),
                       CPU + "\nCPU_PAINT_FALLBACK reason=texture"):
            with self.subTest(source=source), self.assertRaises(ValueError):
                pixels["routes"](source, "ordinary-cpu", ROOT, 1000, SPANS)

    def test_warp_alone_does_not_identify_cpu_painting(self):
        self.assertEqual(pixels["routes"](DEVICE, "wgpu-control", ROOT, 1000, SPANS)["renderer"], "wgpu-control")
        for stream, route in ((DEVICE, "ordinary-cpu"), (CPU, "wgpu-control"),
                              (DEVICE.replace("Cpu", "DiscreteGpu"), "wgpu-control")):
            with self.subTest(route=route), self.assertRaises(ValueError):
                pixels["routes"](stream, route, ROOT, 1000, SPANS)

    def test_same_frames_outside_the_observer_intervals_do_not_count(self):
        with self.assertRaisesRegex(ValueError, "during a visible editor"):
            pixels["routes"](CPU, "ordinary-cpu", ROOT, 1000, {"before": [2, 9], "after": [30, 40]})
