# RFQ — OEM clamp-on AC current probes for a portable power quality analyzer

**Issued:** 2026-12-12 · **Product:** PRISMA ANALYZER (3-phase power quality analyzer, IEC 61000-4-30 Class S target) · **Status:** request for samples and quotation

We are looking for a manufacturer to supply **handheld clamp-on AC current probes with a spring-loaded lever (press to open, like a clamp meter jaw)**, built to our specification with our cable and connector. Please quote the models below and send samples.

## 1. Models

| Model | Rated current (In) | Measuring range | Jaw opening (min.) | Samples |
|---|---|---|---|---|
| A | 100 A rms | 1 A – 120 A | ≥ 20 mm | 4 pcs |
| B | 1000 A rms | 10 A – 1200 A | ≥ 50 mm | 4 pcs |
| C (optional) | 5 A rms | 0.05 A – 6 A | ≥ 15 mm | 2 pcs |

If your standard range differs (e.g., 200 A or 600 A), please offer the closest model.

## 2. Electrical requirements

| Item | Requirement |
|---|---|
| Output | **333 mV rms AC at In** (voltage output, burden resistor inside the probe) |
| Output when disconnected | Safe: no hazardous voltage at the connector with the cable unplugged |
| Ratio error | **≤ 0.5 %** from 10 % to 120 % of In; please state the value at 1 %, 5 %, 10 %, 20 %, 100 % and 120 % |
| Phase error | **≤ 0.5°** at 100 % In, 50/60 Hz; please state the value at the same points |
| Frequency response | 45–65 Hz fundamental; state amplitude and phase response up to **3 kHz** (50th harmonic at 60 Hz) |
| Influence of conductor position | State the error with the conductor off-center in the jaw |
| Linearity and temperature | State the temperature coefficient (−10 °C to +50 °C) |
| Load seen by the output | Our input: > 100 kΩ differential |

**Each unit must ship with a test report** (serial number, ratio and phase error at the points above, test date). We store these values per probe for correction.

## 3. Safety and mechanics

| Item | Requirement |
|---|---|
| Measurement category | **CAT III 300 V** minimum (CAT III 600 V / CAT IV 300 V preferred) |
| Standard | IEC 61010-1 and **IEC 61010-2-032**; state certifications (CE, others) |
| Jaws | Insulated, spring-loaded, lever opening, tactile hand guard / barrier |
| Marking | Current direction arrow (P1 → P2), model, rating, CAT rating, serial number |
| Phase identification | Colored ring or label per probe: **red (L1/A), black (L2/B), gray (L3/C), blue (N)** |
| Environment | Operation −10 °C to +50 °C, 80 % RH non-condensing; drop test 1 m |

## 4. Cable, connector and identification chip (custom)

- **Cable:** 2.0 m (please also quote 3.0 m), 4 conductors, twisted pair for the signal + overall shield, flexible PVC or PUR jacket.
- **Connector:** **M8, 4-pin, A-coded, male plug with knurled screw lock**, overmolded or field-wireable, IP67. It mates with the panel socket Phoenix Contact SACC-DSI-M8FS-4CON-L180 (part no. 1694376). An equivalent mating plug from your supplier is acceptable; send its datasheet.
- **Pinout:**

  | Pin | Signal |
  |---|---|
  | 1 | Output + |
  | 2 | Output − |
  | 3 | 1-Wire data (ID chip) |
  | 4 | GND / shield |

- **Identification chip:** a **Maxim/Analog Devices DS28E07** 1-Wire EEPROM mounted **inside the probe housing** (handle), connected between pin 3 (data) and pin 4 (GND). We program it ourselves at calibration. Please tell us if you can source and mount it, or if we should supply the parts.

## 5. Commercial information requested

1. Unit price for 10, 100 and 500 pcs per model (EXW and DDP Brazil, if possible).
2. Sample cost and lead time; production lead time.
3. MOQ for the custom cable, connector, ID chip and color marking.
4. Datasheet, outline drawing (jaw opening, dimensions, weight) and the test report template.
5. Safety certificates and the test laboratory that issued them.
6. Warranty and calibration stability (drift per year).
7. Option for private labeling (our logo on the housing).

Please reply with the quotation and any deviations from this specification, model by model.
