---
name: energy-bill-audit
description: Audits energy bills and other recurring bills. Checks every line and fee, explains them in plain words, compares the provider's plans, says when to run appliances and heating, and estimates the yearly saving. Use when the user attaches electricity, gas, water, phone or internet bills, asks why a bill is high or what a charge means, or asks whether a time-of-use, flat or other plan would be cheaper.
---

# Energy bill audit

## 1. Reconcile before analysing

Put every line of every bill into one table: bill, period and days, line as printed, quantity, unit, rate, amount, type (usage, fixed, tax, credit, one-off, carried balance). Then run code that checks, for each bill:

- quantity times rate matches each line's amount
- the lines add up to the printed subtotals and total

A mismatch usually means a misread PDF: open the page again and fix the table. If it still does not match, say which bill and by how much, and draw no conclusions from that line. All later arithmetic is run as code too.

Keep kWh, price per kWh and fixed charges in separate columns, because shifting or cutting use never changes a fixed charge. A carried balance or late payment is not this period's cost. Compare bills per day, since periods differ in length, and note any reading marked estimated and any rate change within a period.

## 2. Explain and flag

Give a simple chart of cost and kWh per day across the bills, then each distinct line and fee in one plain sentence. If you cannot tell what a fee is for from the bill or the provider's own pages, say so.

Anything that looks like a billing error (a duplicate charge, an unexplained fee, a rate that differs from the tariff, days billed twice) goes in a list headed "Ask the provider", with the question to ask. A bill and a public tariff cannot show what the account agreed to, so never state it as fact.

## 3. Compare plans

- **Rates come from the provider's current tariff, read in this session**, never from memory. Link it and write "as of <date>". Check the region, customer class, eligibility, exit fees and minimum term. Search with the provider and region only: the bill's name, address and account number stay out of web requests. If the tariff cannot be found, ask the user for it.
- **A time-of-use comparison needs kWh per time band.** A bill that shows only total kWh cannot settle it. Do not assume a split and give an answer. Say that it needs interval data (hourly or finer, usually a download from the provider's account page, or on request), ideally for 12 months. You may give the break-even share of off-peak use at which the two plans cost the same, labelled as such.
- Price each plan on the same usage, including its own fixed charges, tiers, demand charges and taxes. First reprice the current plan and check it reproduces the bills; if it does not, the comparison is wrong somewhere.

## 4. Saving and schedule

- **Appliance and heating times** follow the time bands of the recommended plan. On a flat plan the hour does not change the price, so say that instead of listing cheap hours. A heating schedule also needs to know the heating fuel, the thermostat and when people are home: ask.
- **Count each saving once.** Plan saving is current plan minus new plan, both on current usage. Behaviour saving (moving or cutting use) is then worked out on the new plan's rates. The total is the two added. A refund for a billing error is one-off and unconfirmed, so it stays out of the yearly figure.
- **The yearly number is an estimate.** A few bills do not cover the seasons, and multiplying a winter quarter by four is wrong. Use 12 months of history if the bill or account shows it. Otherwise give a range and state the assumptions: seasons covered, how much use moves, and rates held at today's. If the plan comparison could not be done, the number covers only what could be computed, and says so.

Finish with that one number, its assumptions, and the list of actions with each one's share of it.

## Other recurring bills

The same order applies to water, gas, phone, internet and insurance: reconcile, explain, flag, compare against the provider's current published plans, then one yearly figure. Replace time bands with whatever the price depends on, such as data used or cover level.
