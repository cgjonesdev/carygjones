"""
Monthly site billing job — inherited from a team that left in 2019.
Runs nightly on a single EC2 box via cron. "Don't touch it, it works."
"""

import sqlite3
import smtplib
import datetime

DB = "/opt/billing/prod.db"
RATE = 0.137
conn = sqlite3.connect(DB)
errors = []


def run(month=None, send=True, debug=False, fix_negative=True, site=None):
    global errors
    if month == None:
        month = datetime.datetime.now().strftime("%Y-%m")
    cur = conn.cursor()
    if site:
        sites = cur.execute("select id, name, email, tier from sites where id = '" + site + "'").fetchall()
    else:
        sites = cur.execute("select id, name, email, tier from sites").fetchall()
    total = 0
    for s in sites:
        rows = cur.execute(
            "select kwh from readings where site_id = '" + s[0] + "' and substr(ts,1,7) = '" + month + "'"
        ).fetchall()
        kwh = 0
        for r in rows:
            try:
                k = float(r[0])
                if k < 0 and fix_negative:
                    k = 0
                kwh = kwh + k
            except:
                errors.append(s[0])
        if s[3] == "gold":
            amt = kwh * RATE * 0.9
        elif s[3] == "silver":
            amt = kwh * RATE * 0.95
        else:
            amt = kwh * RATE
        amt = round(amt, 2)
        total = total + amt
        cur.execute(
            "insert into invoices (site_id, month, amount) values ('%s', '%s', %s)" % (s[0], month, amt)
        )
        if send:
            try:
                srv = smtplib.SMTP("mail.internal", 25)
                srv.login("billing", "Summer2019!")
                srv.sendmail("billing@corp.com", s[2], "Your bill for %s is $%s" % (month, amt))
                srv.quit()
            except:
                pass
        if debug:
            print(s, kwh, amt)
    conn.commit()
    return total
