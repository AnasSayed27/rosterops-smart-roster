from datetime import date
from app.enums import CalendarType, LeaveStatus, LeaveType

PODS_DATA = [
    ("Alpha", "Primary enterprise and D2C wellness/apparel brands."),
    ("Bravo", "High-growth beverage, beauty, and home-living accounts."),
    ("Charlie", "Consumer electronics, fitness, and sustainability brands."),
    ("Delta", "Luxury skincare, pet care, and high-volume marketplace accounts."),
]

PROCESSES_DATA = [
    ("Customer Support", "CS", "Omnichannel customer inquiries, tickets, and escalations."),
    ("Abandoned Cart Conversions", "ACC", "Outbound/chat recovery for incomplete checkouts."),
    ("Retention", "RET", "Subscription saves, churn prevention, and loyalty outreach."),
    ("Non-Delivery Report", "NDR", "Logistics exception resolution and re-attempt coordination."),
    ("Order Verification", "OV", "COD confirmation and fraud-check order validation."),
]

# (key, name, email, role, pod_name, is_lead, weekly_off, pref_off, max_days, shift)
EMPLOYEES_DATA = [
    ("emp_01", "Aarav Mehta", "aarav.mehta@opsroster.io", "Pod Lead", "Alpha", True, [6], [], 6, "DAY"),
    ("emp_02", "Priya Nair", "priya.nair@opsroster.io", "Brand Ops Specialist", "Alpha", False, [6], [5], 6, "DAY"),
    ("emp_03", "Rohan Kulkarni", "rohan.kulkarni@opsroster.io", "Senior CS Specialist", "Alpha", False, [2], [], 6, "DAY"),
    ("emp_04", "Sneha Iyer", "sneha.iyer@opsroster.io", "Brand Ops Specialist", "Alpha", False, [6], [5], 6, "DAY"),
    ("emp_05", "Kabir Joshi", "kabir.joshi@opsroster.io", "Conversions Specialist", "Alpha", False, [6], [], 6, "DAY"),
    ("emp_06", "Vikram Rao", "vikram.rao@opsroster.io", "Senior CS Specialist", "Alpha", False, [3], [], 6, "DAY"),
    ("emp_07", "Ananya Verma", "ananya.verma@opsroster.io", "NDR & ACC Specialist", "Alpha", False, [6], [], 6, "DAY"),
    ("emp_08", "Dev Sharma", "dev.sharma@opsroster.io", "Cross-Trained Floater", "Alpha", False, [6], [], 6, "DAY"),
    ("emp_09", "Nandini Pillai", "nandini.pillai@opsroster.io", "Ops Associate", "Alpha", False, [1], [], 6, "DAY"),
    ("emp_10", "Meera Krishnan", "meera.krishnan@opsroster.io", "Pod Lead", "Bravo", True, [6], [], 6, "DAY"),
    ("emp_11", "Arjun Kapoor", "arjun.kapoor@opsroster.io", "Multi-Brand Specialist", "Bravo", False, [6], [], 6, "DAY"),
    ("emp_12", "Divya Menon", "divya.menon@opsroster.io", "Brand Ops Specialist", "Bravo", False, [6], [5], 6, "DAY"),
    ("emp_13", "Siddharth Bose", "siddharth.bose@opsroster.io", "Brand Ops Specialist", "Bravo", False, [6], [], 6, "DAY"),
    ("emp_14", "Tanya Bhatia", "tanya.bhatia@opsroster.io", "Senior CS Specialist", "Bravo", False, [4], [], 6, "DAY"),
    ("emp_15", "Karan Malhotra", "karan.malhotra@opsroster.io", "Retention & OV Specialist", "Bravo", False, [6], [], 6, "DAY"),
    ("emp_16", "Isha Chaturvedi", "isha.chaturvedi@opsroster.io", "Cross-Trained Floater", "Bravo", False, [6], [], 6, "DAY"),
    ("emp_17", "Pranav Shetty", "pranav.shetty@opsroster.io", "Ops Associate", "Bravo", False, [0], [4], 6, "DAY"),
    ("emp_18", "Ritika Bansal", "ritika.bansal@opsroster.io", "Ops Associate", "Bravo", False, [6], [], 6, "DAY"),
    ("emp_19", "Nikhil Desai", "nikhil.desai@opsroster.io", "Pod Lead", "Charlie", True, [6], [], 6, "DAY"),
    ("emp_20", "Pooja Reddy", "pooja.reddy@opsroster.io", "Senior CS Specialist", "Charlie", False, [3], [], 6, "DAY"),
    ("emp_21", "Harsh Vardhan", "harsh.vardhan@opsroster.io", "Brand Ops Specialist", "Charlie", False, [6], [5], 6, "DAY"),
    ("emp_22", "Nisha Patel", "nisha.patel@opsroster.io", "Brand Ops Specialist", "Charlie", False, [6], [], 6, "DAY"),
    ("emp_23", "Rahul Sengupta", "rahul.sengupta@opsroster.io", "Senior CS Specialist", "Charlie", False, [2], [], 6, "DAY"),
    ("emp_24", "Ishita Roy", "ishita.roy@opsroster.io", "Conversions Specialist", "Charlie", False, [6], [], 6, "DAY"),
    ("emp_25", "Manish Tiwari", "manish.tiwari@opsroster.io", "NDR Specialist", "Charlie", False, [6], [], 6, "DAY"),
    ("emp_26", "Gaurav Jain", "gaurav.jain@opsroster.io", "Cross-Trained Floater", "Charlie", False, [6], [], 6, "DAY"),
    ("emp_27", "Swati Mishra", "swati.mishra@opsroster.io", "Ops Associate", "Charlie", False, [1], [], 6, "DAY"),
    ("emp_28", "Kavya Nambiar", "kavya.nambiar@opsroster.io", "Pod Lead", "Delta", True, [6], [], 6, "DAY"),
    ("emp_29", "Varun Chawla", "varun.chawla@opsroster.io", "Brand Ops Specialist", "Delta", False, [6], [], 6, "DAY"),
    ("emp_30", "Shreya Kulkarni", "shreya.kulkarni@opsroster.io", "Brand Ops Specialist", "Delta", False, [6], [5], 6, "DAY"),
    ("emp_31", "Aditya Sinha", "aditya.sinha@opsroster.io", "Brand Ops Specialist", "Delta", False, [6], [], 6, "DAY"),
    ("emp_32", "Neha Agarwal", "neha.agarwal@opsroster.io", "High-Volume CS Specialist", "Delta", False, [1], [], 6, "DAY"),
    ("emp_33", "Tarun Khanna", "tarun.khanna@opsroster.io", "High-Volume CS Specialist", "Delta", False, [3], [], 6, "DAY"),
    ("emp_34", "Ritu Saxena", "ritu.saxena@opsroster.io", "NDR & Retention Specialist", "Delta", False, [6], [], 6, "DAY"),
    ("emp_35", "Akash Verma", "akash.verma@opsroster.io", "Cross-Trained Floater", "Delta", False, [6], [], 6, "DAY"),
    ("emp_36", "Simran Kaur", "simran.kaur@opsroster.io", "Ops Associate", "Delta", False, [4], [], 6, "DAY"),
]

# (name, code, pod_name, tier, rules[(proc, cal, custom_days, min_staff, prio)], assigns[(emp_key, proc, is_primary)])
BRANDS_DATA = [
    ("VeloWear", "VELO", "Alpha", "ENTERPRISE", [
        ("CS", CalendarType.NO_SUNDAYS_OR_HOLIDAYS, [], 1, 1),
        ("ACC", CalendarType.NO_SUNDAYS_OR_HOLIDAYS, [], 1, 2),
        ("NDR", CalendarType.NO_SUNDAYS_OR_HOLIDAYS, [], 1, 2),
    ], [("emp_02", "CS", True), ("emp_02", "ACC", True), ("emp_02", "NDR", True)]),
    ("LumaSkin", "LUMA", "Alpha", "GROWTH", [
        ("CS", CalendarType.DAYS_365, [], 1, 1),
        ("RET", CalendarType.EXCEPT_PUBLIC_HOLIDAYS, [], 1, 2),
    ], [("emp_03", "CS", True), ("emp_03", "RET", True)]),
    ("KoraFit", "KORA", "Alpha", "STANDARD", [
        ("CS", CalendarType.NO_SUNDAYS_OR_HOLIDAYS, [], 1, 1),
        ("OV", CalendarType.NO_SUNDAYS_OR_HOLIDAYS, [], 1, 2),
    ], [("emp_04", "CS", True), ("emp_04", "OV", True)]),
    ("ZestBrew", "ZEST", "Alpha", "STANDARD", [
        ("ACC", CalendarType.NO_SUNDAYS_OR_HOLIDAYS, [], 1, 1),
        ("NDR", CalendarType.CUSTOM_DAYS, [0, 1, 2, 3, 4], 1, 2),
    ], [("emp_05", "ACC", True), ("emp_05", "NDR", True)]),
    ("ApexGear", "APEX", "Alpha", "ENTERPRISE", [
        ("CS", CalendarType.DAYS_365, [], 1, 1),
        ("ACC", CalendarType.NO_SUNDAYS_OR_HOLIDAYS, [], 1, 2),
        ("NDR", CalendarType.NO_SUNDAYS_OR_HOLIDAYS, [], 1, 2),
    ], [("emp_06", "CS", True), ("emp_08", "CS", False), ("emp_07", "ACC", True), ("emp_07", "NDR", True)]),
    ("NavaTea", "NAVA", "Bravo", "STANDARD", [
        ("CS", CalendarType.NO_SUNDAYS_OR_HOLIDAYS, [], 1, 1),
        ("ACC", CalendarType.NO_SUNDAYS_OR_HOLIDAYS, [], 1, 2),
    ], [("emp_11", "CS", True), ("emp_11", "ACC", True)]),
    ("PuraOil", "PURA", "Bravo", "STANDARD", [
        ("CS", CalendarType.NO_SUNDAYS_OR_HOLIDAYS, [], 1, 1),
        ("OV", CalendarType.NO_SUNDAYS_OR_HOLIDAYS, [], 1, 2),
    ], [("emp_11", "CS", True), ("emp_11", "OV", True)]),
    ("SolaGlow", "SOLA", "Bravo", "GROWTH", [
        ("CS", CalendarType.EXCEPT_PUBLIC_HOLIDAYS, [], 1, 1),
        ("ACC", CalendarType.EXCEPT_PUBLIC_HOLIDAYS, [], 1, 2),
        ("RET", CalendarType.NO_SUNDAYS_OR_HOLIDAYS, [], 1, 3),
    ], [("emp_12", "CS", True), ("emp_12", "ACC", True), ("emp_12", "RET", True)]),
    ("MintCraft", "MINT", "Bravo", "STANDARD", [
        ("CS", CalendarType.NO_SUNDAYS_OR_HOLIDAYS, [], 1, 1),
        ("NDR", CalendarType.NO_SUNDAYS_OR_HOLIDAYS, [], 1, 2),
    ], [("emp_13", "CS", True), ("emp_13", "NDR", True)]),
    ("NordicHome", "NORD", "Bravo", "ENTERPRISE", [
        ("CS", CalendarType.DAYS_365, [], 1, 1),
        ("RET", CalendarType.NO_SUNDAYS_OR_HOLIDAYS, [], 1, 2),
        ("OV", CalendarType.NO_SUNDAYS_OR_HOLIDAYS, [], 1, 2),
    ], [("emp_14", "CS", True), ("emp_16", "CS", False), ("emp_15", "RET", True), ("emp_15", "OV", True)]),
    ("OrbiSound", "ORBI", "Charlie", "GROWTH", [
        ("CS", CalendarType.DAYS_365, [], 1, 1),
        ("ACC", CalendarType.NO_SUNDAYS_OR_HOLIDAYS, [], 1, 2),
    ], [("emp_20", "CS", True), ("emp_20", "ACC", True)]),
    ("VerdantCo", "VERD", "Charlie", "STANDARD", [
        ("CS", CalendarType.NO_SUNDAYS_OR_HOLIDAYS, [], 1, 1),
        ("RET", CalendarType.NO_SUNDAYS_OR_HOLIDAYS, [], 1, 2),
    ], [("emp_21", "CS", True), ("emp_21", "RET", True)]),
    ("GlideRun", "GLID", "Charlie", "GROWTH", [
        ("CS", CalendarType.NO_SUNDAYS_OR_HOLIDAYS, [], 1, 1),
        ("NDR", CalendarType.NO_SUNDAYS_OR_HOLIDAYS, [], 1, 2),
        ("OV", CalendarType.CUSTOM_DAYS, [0, 1, 2, 3, 4], 1, 3),
    ], [("emp_22", "CS", True), ("emp_22", "NDR", True), ("emp_22", "OV", True)]),
    ("PulseTech", "PULS", "Charlie", "ENTERPRISE", [
        ("CS", CalendarType.DAYS_365, [], 1, 1),
        ("ACC", CalendarType.EXCEPT_PUBLIC_HOLIDAYS, [], 1, 2),
        ("NDR", CalendarType.NO_SUNDAYS_OR_HOLIDAYS, [], 1, 2),
    ], [("emp_23", "CS", True), ("emp_26", "CS", False), ("emp_24", "ACC", True), ("emp_25", "NDR", True)]),
    ("CrestPeak", "CRES", "Delta", "GROWTH", [
        ("CS", CalendarType.NO_SUNDAYS_OR_HOLIDAYS, [], 1, 1),
        ("ACC", CalendarType.NO_SUNDAYS_OR_HOLIDAYS, [], 1, 2),
    ], [("emp_29", "CS", True), ("emp_29", "ACC", True)]),
    ("AuraLuxe", "AURA", "Delta", "ENTERPRISE", [
        ("CS", CalendarType.EXCEPT_PUBLIC_HOLIDAYS, [], 1, 1),
        ("RET", CalendarType.EXCEPT_PUBLIC_HOLIDAYS, [], 1, 2),
        ("OV", CalendarType.NO_SUNDAYS_OR_HOLIDAYS, [], 1, 3),
    ], [("emp_30", "CS", True), ("emp_30", "RET", True), ("emp_30", "OV", True)]),
    ("BarkBoxIn", "BARK", "Delta", "STANDARD", [
        ("CS", CalendarType.NO_SUNDAYS_OR_HOLIDAYS, [], 1, 1),
        ("NDR", CalendarType.NO_SUNDAYS_OR_HOLIDAYS, [], 1, 2),
    ], [("emp_31", "CS", True), ("emp_31", "NDR", True)]),
    ("UrbanCart", "URBN", "Delta", "ENTERPRISE", [
        ("CS", CalendarType.DAYS_365, [], 2, 1),
        ("NDR", CalendarType.NO_SUNDAYS_OR_HOLIDAYS, [], 1, 2),
        ("RET", CalendarType.EXCEPT_PUBLIC_HOLIDAYS, [], 1, 2),
    ], [("emp_32", "CS", True), ("emp_33", "CS", True), ("emp_35", "CS", False), ("emp_34", "NDR", True), ("emp_34", "RET", True)]),
]

HOLIDAYS_DATA = [
    (date(2026, 12, 25), "Christmas Day", True),
    (date(2027, 1, 1), "New Year's Day", True),
    (date(2027, 1, 26), "Republic Day", True),
]

LEAVES_DATA = [
    ("emp_02", date(2026, 12, 14), date(2026, 12, 15), LeaveType.PLANNED_LEAVE, LeaveStatus.APPROVED, "Family wedding travel"),
    ("emp_11", date(2026, 12, 21), date(2026, 12, 22), LeaveType.PLANNED_LEAVE, LeaveStatus.APPROVED, "Year-end personal leave"),
    ("emp_32", date(2026, 12, 18), date(2026, 12, 18), LeaveType.COMP_OFF, LeaveStatus.APPROVED, "Comp-off for weekend escalation"),
    ("emp_24", date(2026, 12, 10), date(2026, 12, 10), LeaveType.SICK_LEAVE, LeaveStatus.APPROVED, "Medical rest"),
    ("emp_14", date(2027, 1, 11), date(2027, 1, 12), LeaveType.PLANNED_LEAVE, LeaveStatus.APPROVED, "Scheduled annual leave"),
    ("emp_29", date(2026, 12, 28), date(2026, 12, 29), LeaveType.PLANNED_LEAVE, LeaveStatus.PENDING, "Awaiting pod lead approval"),
]
