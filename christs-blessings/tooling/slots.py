"""Posting slots for a week starting Monday <YYYY-MM-DD>, as IST ISO strings.
Shorts: 07:00 America/New_York every day. Long videos: 00:30 America/Los_Angeles on Monday (long1, prayer), Thursday (long2, prayer)
and Saturday (long3, Bible story) = 14:00 IST (13:00 during US DST), 03:30 ET.
Why 00:30 Pacific (2 Jan 2027): Metricool's YouTube "Video Uploads per day" quota resets at midnight Pacific and is shared
with the account's other brand; long videos booked at 20:00 ET (end of the quota day) failed on 30 Dec-1 Jan.
python3 slots.py 2026-10-26
"""
import json, sys
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo
ET, IST, PT = ZoneInfo("America/New_York"), ZoneInfo("Asia/Kolkata"), ZoneInfo("America/Los_Angeles")
mon = date.fromisoformat(sys.argv[1])
def ist(d, hh):
    return datetime.combine(d, time(hh, 0), ET).astimezone(IST).strftime("%Y-%m-%dT%H:%M:%S")
# Shorts post at 07:00 ET on the same calendar day as the IST date (Mon-Sun)
shorts = [ist(mon + timedelta(days=i), 7) for i in range(7)]
def ist_pt(d):
    return datetime.combine(d, time(0, 30), PT).astimezone(IST).strftime("%Y-%m-%dT%H:%M:%S")
longs = {"long1": ist_pt(mon), "long2": ist_pt(mon + timedelta(days=3)), "long3": ist_pt(mon + timedelta(days=5))}
print(json.dumps({"shorts": shorts, **longs}, indent=1))
