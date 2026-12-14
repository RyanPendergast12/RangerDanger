# Fuel tracking

Hand-logged fill-ups and odometer readings. This is local record keeping: nothing here reads the vehicle, and no
OBD fuel-rate reading is used. **Nothing measures fuel economy automatically.** Economy appears only when you log
fill-ups carefully. Nothing has been tested on a real truck.

## How to log a fill-up
1. Fill to the first click of the pump, every time, and note the odometer.
2. Enter the date, odometer (km), litres and the total cost. Cost may be left empty if you do not know it.
3. Leave **full tank** on. Turn it off for a partial fill; its litres are added to the next full fill.
4. Turn on **missed before** if you know an earlier fill-up was not logged. Economy cannot be worked out across the
   gap, so the chain restarts at this fill-up.
5. Only the numbers and an optional short note are stored. No card, station or location.

Rules: litres above 0 and at most 150; cost above 0 or empty; odometer 0 to 3,000,000 km; the date may not be before
1990 or later than tomorrow. The odometer may not fall below an earlier entry, rise above a later one, or equal
another day's entry (driving uses fuel). Two entries on the same day may share a reading. Implausible economy
(under 2 or over 60 US mpg between two full fills) is kept but flagged **suspect**, so a typo stays visible. A fill-up
with a higher odometer than the vehicle's raises the vehicle's odometer.

## What the numbers mean
- **Economy** (full-tank method): distance between two full fill-ups, divided into the litres of every fill-up after
  the earlier one, up to and including the later one. Shown as L/100 km and US mpg from the same unrounded numbers.
  The first full fill-up has no value. A missed fill-up or a non-increasing odometer gives no value, with the reason.
- **Cost per km and per day** appear only when every fill-up in the interval has a cost.
- **Monthly table**: spend, litres and average price per litre by calendar month. Distance is the odometer change from
  the previous month's last fill-up to this month's last, shown only when both were full tanks and the previous month
  has fill-ups. Months with fewer than 2 fill-ups or a missed fill-up are marked incomplete.
- **Spend split**: spend = distance x price per litre x litres per km. The change between two months is divided among
  those three factors with a logarithmic-mean (LMDI) split, so the parts add up exactly. If any factor is unknown for
  either month, it says `unknown` and attributes nothing. The causes listed are things to check, each marked
  `none yet`, `supported by data` or `contradicted by data` from the numbers alone.

## Honest limits
- Spending is not fuel economy, and a bigger bill is not a fault. It can be more driving or a higher price.
- A change in economy needs distance-matched data, and fill-ups cannot say why economy changed.
- Hand-logged data has typos and missed fill-ups. Pump click-off varies, so single intervals are noisy; look at
  several.
- A fuel leak or a smell of fuel is a safety issue. Stop and have it inspected.
- Demo data for the simulated vehicle is synthetic and labelled so. The real vehicle never receives it.

## Arithmetic for "spend went up 6 times"
Litres = spend / price per litre, and distance = litres / (L per 100 km) x 100. At an illustrative $1.25 per litre,
$50 is 40 L and $300 is 240 L: 200 L more. At 10 L/100 km that is 400 km versus 2,400 km. The same 6x can come from
6x the distance, 6x the litres per km, or any mix such as price x2 and distance x3 (2 x 3 = 6). The split above tells
these apart once two months of continuous full-tank data exist. These are example numbers, not anyone's truck.
