"""PAM bridge: parse Arduino lines and send real OSC packets over UDP."""
import socket
import struct

from residual_heat.sensor import OscOut, handle_line, osc_message


def test_osc_message_format():
    m = osc_message("/pam/fvfm", 0.5)
    assert m[:12] == b"/pam/fvfm\0\0\0"
    assert m[12:16] == b",f\0\0"
    assert struct.unpack(">f", m[16:20])[0] == 0.5


def test_handle_lines_sends_udp():
    rx = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    rx.bind(("127.0.0.1", 0))
    rx.settimeout(2)
    osc = OscOut([("127.0.0.1", rx.getsockname()[1])])
    r = handle_line("R,measure,1234,850,120\n", osc, echo=False)
    assert r["phase"] == "measure" and r["full"] == 850
    assert rx.recv(1024).startswith(b"/pam/raw")
    c = handle_line("P,5000,100.0,900.0,6000.0,40.0,23.1,0.420\n", osc, echo=False)
    assert abs(c["fvfm"] - 0.42) < 1e-6
    assert rx.recv(1024).startswith(b"/pam/cycle")
    assert rx.recv(1024).startswith(b"/pam/fvfm")
    assert handle_line("garbage", osc, echo=False) is None
