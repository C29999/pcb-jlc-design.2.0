import copy
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from check_schematic_delivery import audit
from build_html_schematic import build
from reader_fixture import fixture,write_fixture


class DeliveryTests(unittest.TestCase):
    def setUp(self): self.svg,self.data=fixture()
    def codes(self,svg=None,data=None): return {e['code'] for e in audit(svg or self.svg,data or self.data)['errors']}
    def test_connected_example(self): self.assertEqual(self.codes(),set())
    def test_reject_multiple_svg(self): self.assertIn('single_sheet',self.codes(self.svg.replace('</svg>','<svg/></svg>')))
    def test_missing_controller(self): self.assertIn('controller_missing',self.codes(self.svg.replace('class="component" data-ref="U1"','class="missing" data-ref="U1"')))
    def test_missing_frame(self): self.assertIn('module_frame',self.codes(self.svg.replace('class="module-frame"','class="decoration"',1)))
    def test_pin_wrong_net(self): self.assertIn('pin_mapping',self.codes(self.svg.replace('data-pin="3" data-net="PWM"','data-pin="3" data-net="GND"')))
    def test_wire_not_touching_pin(self): self.assertIn('unwired_pin',self.codes(self.svg.replace('1370,230 1450,230','1371,230 1450,230')))
    def test_passive_label_stubs(self):
        svg=self.svg.replace('200,230 500,230','200,230 210,230').replace('200,370 500,370','200,370 210,370')
        self.assertIn('isolated_passive',self.codes(svg));self.assertIn('split_local_net',self.codes(svg))
    def test_cross_net_short(self): self.assertIn('cross_net_touch',self.codes(self.svg.replace('1370,370 1750,370','1370,370 1750,370 1750,230')))
    def test_junction_at_crossing_can_short_nets(self):
        extra='<line class="wire" data-wire="GND" x1="300" y1="200" x2="300" y2="300"/><circle class="junction" data-net="3V3" cx="300" cy="230" r="3"/>'
        self.assertIn('cross_net_touch',self.codes(self.svg.replace('</svg>',extra+'</svg>')))
    def test_floating_port_is_not_connection_evidence(self):
        self.assertIn('port_unwired',self.codes(self.svg.replace('x="1750" y="800" dy="-7"','x="1750" y="801" dy="-7"')))
    def test_nc_not_common_network(self):
        d=copy.deepcopy(self.data);d['components'][2]['pins']['5']['net']='NC';self.assertIn('net_name',self.codes(data=d))
    def test_nc_pin_cannot_touch_wire(self):
        self.assertIn('nc_connected',self.codes(self.svg.replace('660,370 900,370','660,370 900,370 900,440')))
    def test_mismatched_supplier_code(self): self.assertIn('package_code',self.codes(self.svg.replace('data-package-code="C12345"','data-package-code="C99999"')))
    def test_same_board_has_one_reader(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);s,d=write_fixture(root/'src');out=root/'out/schematic.html';build(s,d,out)
            html=out.read_text(encoding='utf-8');self.assertEqual(html.count('id="svg-board"'),1)
            self.assertIn('id="document-nav"',html);self.assertNotIn('STM32',html)
            with self.assertRaises(FileExistsError):build(s,d,out)


if __name__=='__main__':unittest.main()
