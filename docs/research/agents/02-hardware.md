# 02 Hardware: findings log

Date: 2026-12-11. Desk research only. Nothing bought, nothing tested on the truck.

## Findings
1. Recommend OBDLink EX, $69.95: J1850 PWM, USB, documented AT + ST commands.
2. Some EX rev 2.7.1 units have a confirmed hardware fault and production is paused. The maker says under 0.5% of users.
3. vLinker FS USB lost its FORScan recommendation on 2025-02-05.
4. OBDLink SX is out of stock and obsolete. OBDLink CX has no J1850.
5. Cheap ELM327 clones often lack J1850 PWM wiring.
6. The EX runs from USB power alone, so "adapter answers" does not mean "truck is connected". Check `ATRV`.
7. OBD sampling is too slow for cranking dips. PicoScope 2204A is the ready-made answer.
8. Freematics MK2 with the PWM option ($475) is the only in-stock PWM simulator found.

## Main sources
- OBDLink: [EX](https://www.obdlink.com/products/obdlink-ex/), [MX+](https://www.obdlink.com/products/obdlink-mxp/), [SX](https://www.obdlink.com/products/obdlink-sx/), [fault notice](https://www.obdlink.com/support/ex/obdlink-ex-can-error-7-2-1/), [reference manual](https://www.scantool.net/scantool/downloads/98/stn1100-frpm.pdf)
- FORScan: [news](https://forscan.org/), [adapter article](https://forum.forscan.org/viewtopic.php?t=6142), [EX thread](https://forum.forscan.org/viewtopic.php?t=31097), [clone thread](https://forum.forscan.org/viewtopic.php?p=5601)
- USB ID: [open-obd-gui PR 4](https://github.com/nicremo/open-obd-gui/pull/4)
- Clones lacking pins 2/10 (search only): [Ford Transit Forum](https://fordtransit.org/forum/viewtopic.php?f=5&start=60&t=183354), [Talkford](https://www.talkford.com/threads/elm327-interface-not-connecting-to-ecu.194099/page-2)
- Laptop prices (search only): [eBay](https://www.ebay.com/sch/i.html?_nkw=refurbished+dell+latitude+laptops&_sop=12), [Walmart](https://www.walmart.com/c/kp/refurbished-latitude)
- Everything else: [HARDWARE-COMPARISON.md](../HARDWARE-COMPARISON.md)

## Conflicts
- EX fault: the maker first said firmware cannot fix it, then announced a beta firmware workaround.
- vLinker FS: withdrawn on FORScan's news page, still linked on its download page, and Vgate still says "recommended".
- Fuse 29: 20 A in one chart, 15 A in another. Owner reports say 20 A in the passenger kick panel; another guide puts the box at the driver's end of the dash.
- Openport 2.0: sources disagree on J1850.

## Unknowns
- Whether the EX fault can affect J1850 PWM. Our "probably not" is an inference.
- Which EX revision ships today.
- Real sample rate on this truck, and whether the link survives cranking.
- Ford's own statement of the OBD port location.
- EX USB ID from the maker, and its draw when USB is unplugged.
- Prices for VCX NANO, ECUsim, LabJack and laptops.
- Pololu regulator stock; the right switched power feed; load-dump protection for a permanent install.
