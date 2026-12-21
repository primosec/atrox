from __future__ import annotations

ROUTE = (
    "Iface\tDestination\tGateway \tFlags\tRefCnt\tUse\tMetric\tMask\t\tMTU\tWindow\tIRTT\n"
    "eth0\t00000000\t010AA8C0\t0003\t0\t0\t100\t00000000\t0\t0\t0\n"
    "wlan0\t00000000\t0100140A\t0003\t0\t0\t600\t00000000\t0\t0\t0\n"
    "docker0\t000011AC\t00000000\t0001\t0\t0\t0\t0000FFFF\t0\t0\t0\n"
    "eth0\t000AA8C0\t00000000\t0001\t0\t0\t100\t00FFFFFF\t0\t0\t0\n"
    "wlan0\t0000140A\t00000000\t0001\t0\t0\t600\t00FCFFFF\t0\t0\t0\n"
    "eth1\t007100CB\t00000000\t0001\t0\t0\t0\t00FFFFFF\t0\t0\t0\n"
    "eth0\t0900140A\t010AA8C0\t0007\t0\t0\t0\tFFFFFFFF\t0\t0\t0\n"
    "eth0\t00001E0A\t00000000\t0201\t0\t0\t0\t0000FFFF\t0\t0\t0\n"
    "eth0\t00001E0A\t00000000\t0000\t0\t0\t0\t0000FFFF\t0\t0\t0\n"
    "eth0\tZZZZZZZZ\t00000000\t0001\t0\t0\t0\t00FFFFFF\t0\t0\t0\n"
    "eth0\t010AA8C0\t00000000\t0001\t0\t0\t0\t00FFFFFF\t0\t0\t0\n"
    "linha quebrada\n"
)

FIB_TRIE = """Main:
  +-- 0.0.0.0/0 3 0 5
     |-- 0.0.0.0
        /0 universe UNICAST
     +-- 127.0.0.0/8 2 0 2
        +-- 127.0.0.0/31 1 0 0
           |-- 127.0.0.0
              /8 host LOCAL
           |-- 127.0.0.1
              /32 host LOCAL
        |-- 127.255.255.255
           /32 link BROADCAST
     +-- 192.168.10.0/24 2 0 2
        |-- 192.168.10.0
           /24 link UNICAST
        |-- 192.168.10.20
           /32 host LOCAL
        |-- 192.168.10.255
           /32 link BROADCAST
Local:
  +-- 0.0.0.0/0 3 0 5
     |-- 192.168.10.20
        /32 host LOCAL
     |-- 10.20.0.7
        /32 host LOCAL
"""

IF_INET6 = (
    "00000000000000000000000000000001 01 80 10 80       lo\n"
    "fd000000000000000000000000000014 02 40 00 80     eth0\n"
    "fe800000000000000000000000000014 02 40 20 80     eth0\n"
    "curto 02 40 20 80 eth0\n"
)

ARP = (
    "IP address       HW type     Flags       HW address            Mask     Device\n"
    "192.168.10.1     0x1         0x2         50:c7:bf:00:00:01     *        eth0\n"
    "192.168.10.30    0x1         0x2         52:54:00:12:34:56     *        eth0\n"
    "192.168.10.31    0x1         0x6         02:42:ac:11:00:02     *        eth0\n"
    "192.168.10.32    0x1         0x2         3a:11:22:33:44:55     *        eth0\n"
    "192.168.10.40    0x1         0x0         00:00:00:00:00:00     *        eth0\n"
    "192.168.10.41    0x1         0x2         00:00:00:00:00:00     *        eth0\n"
    "192.168.10.42    0x20        0x2         b8:27:eb:00:00:01     *        ib0\n"
    "192.168.10.43    0x1         0x2         zz:27:eb:00:00:01     *        eth0\n"
    "10.20.0.1        0x1         0x2         b8:27:eb:aa:bb:cc     *        wlan0\n"
    "999.1.1.1        0x1         0x2         b8:27:eb:aa:bb:cc     *        wlan0\n"
    "192.168.10.1     0x1         0x2         aa:aa:aa:aa:aa:aa     *        eth0\n"
    "incompleta\n"
)
