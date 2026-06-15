# Design Tradeoffs

> **Note to self — make this yours.** The points below are the real decisions on this
> board, scaffolded so you can expand each in your own words. This is the document an
> interviewer will use to test whether you understand your own design, so the analysis
> should read as *your* reasoning, not a spec sheet. Rewrite freely; delete this note
> before publishing.

## 1. LDO vs. switching regulator for the 3.3 V rail
**Decision:** AP2112K-3.3 linear LDO, not a buck converter.
**Why:** peak load is only ~90 mA (see [design-intent.md](design-intent.md) §2), so the
LDO's linear loss is thermally trivial (~37 mW drop at 90 mA from a 3.7 V cell). A buck
would add switching noise right next to the barometer and IMU for no real efficiency win
at this current. The simpler, quieter part is the better engineering choice here.
*(Expand: dropout headroom at end-of-charge vs. low battery; noise budget for the ADC-class
sensors.)*

## 2. Mixed-signal partitioning — the ferrite-isolated AVDD rail
**Decision:** sensors are fed `+3V3` through a ferrite bead + local bulk cap (`AVDD`),
joined to the main rail at a single point.
**Why:** the MS5611 (24-bit) and the IMU are noise-sensitive; the ferrite + decoupling
keeps digital switching transients off their supply, and the single-point tie avoids a
ground/return loop. The L2 ground plane stays solid under the sensors and the USB pair as
the clean reference.
*(Expand: why ferrite vs. a second LDO; what the bulk cap value buys you; star-point
grounding.)*

## 3. High-g sensor selection — and its honest limit
**Decision:** LSM6DSO32 (±32 g accel + gyro) for v1; ADXL375 (±200 g) noted as a v2 add.
**Why:** ±32 g covers coast/apogee/recovery and most of the flight, with a combined
accel+gyro in one cheap part. **The honest limitation:** the launch/ignition spike can
exceed ±32 g and will clip — which is why a dedicated ±200 g accelerometer is the planned
v2 improvement. Calling out a known limitation (and the fix) is part of the design.
*(Expand: sample-rate vs. event you're trying to capture; how clipping affects the velocity
integral.)*

## 4. SPI NOR flash vs. microSD
**Decision:** W25Q128 (16 MB SPI NOR), not a microSD card.
**Why:** a soldered flash chip means a clean, compact layout with no card-detect logic, no
mechanical connector to survive ~50 g launch and vibration, and deterministic write timing.
16 MB is far more than a single flight of log data needs.
*(Expand: write-bandwidth math for your log rate; wear/erase-block considerations.)*

## 5. The clearance-vs-pad-pitch routing insight
**Decision / debugging story:** the autorouter initially stalled and DRC flagged many
"clearance" violations around the fine-pitch parts. Root cause: the net-class clearance
(0.2 mm) was *wider than the pad-to-pad gap* of the LGA/SOT fine-pitch footprints — so it
both flagged adjacent pads as violations **and** physically blocked the router from fanning
traces into those pads. Tightening the clearance to a still-cheap 0.127 mm (5 mil, standard
JLCPCB 4-layer) cleared the false violations and unblocked routing.
**Takeaway:** sanity-check design-rule clearance against your *tightest* footprint pitch
before blaming the router or the layout.
*(Expand: how you verified 0.127 mm was within the fab's cheap-tier spec; the plane
de-fragmentation that followed.)*

## Form factor & environment (constraints that shaped everything)
- ~57 × 27 mm to fit a 24–29 mm body tube; 2× M2 mounting holes.
- Survive ~50 g launch + vibration: low-profile parts, no tall electrolytics, generous
  ground via stitching, secured LiPo.
- Barometer kept away from direct airflow (vent the enclosure, not the sensor port).
