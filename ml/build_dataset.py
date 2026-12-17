"""Generate a documented, reproducible civic grievance dataset across 7 departments.

Follows Table 2.1 (Proposed dataset fields) and Section 2.3 (Dataset description):
- Departments: Roads, Water Supply, Electricity, Sanitation, Drainage, Public Health, Others
- Removes exact duplicates on normalized complaint text
- Generates data/grievances_dataset.csv and data/dataset_card.json
"""

from __future__ import annotations

import csv
import json
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path

from ml.preprocess import preprocess_text

DEPARTMENTS = [
    "Roads",
    "Water Supply",
    "Electricity",
    "Sanitation",
    "Drainage",
    "Public Health",
    "Others",
]

WARDS = [f"Ward {i:02d}" for i in range(1, 13)]
CHANNELS = ["Web Portal", "Mobile App", "Helpline Transcript", "Kiosk"]

LOCATIONS = [
    "near the government primary school",
    "beside the central bus stand",
    "outside the railway underpass",
    "along MG Road junction",
    "in front of the community market",
    "behind the district library",
    "near Gandhi Chowk circle",
    "inside Shastri Nagar lane 4",
    "opposite the municipal park",
    "at Ambedkar Nagar crossroad",
    "near the main hospital gate",
    "along Station Road stretch",
    "beside Sector 7 shopping complex",
    "near the old post office",
    "outside the college main entrance",
    "in Patel Colony block B",
]

TIME_PHRASES = [
    "since yesterday morning",
    "for the past three days",
    "for over a week now",
    "since last Friday",
    "for nearly two weeks",
    "since the recent heavy rain",
    "every evening this month",
    "since early morning today",
]

URGENCY_TAILS = [
    "Commuters and senior citizens are facing serious trouble.",
    "Immediate inspection and repair are requested.",
    "Local residents have raised this issue multiple times.",
    "Children walking to school are at risk of injury.",
    "Please assign a field team as soon as possible.",
    "The condition has worsened noticeably over the weekend.",
    "Several households in this stretch are affected.",
    "",
]

# Structured scenario templates per department with varied vocabulary and realistic edge cases
DEPARTMENT_SCENARIOS: dict[str, list[str]] = {
    "Roads": [
        "There is a deep pothole {loc} causing two-wheelers to skid {time}. {tail}",
        "The asphalt surface has completely crumbled {loc}, leaving sharp gravel and uneven craters. {tail}",
        "A large sinkhole opened up on the main carriageway {loc} {time}. {tail}",
        "The speed breaker {loc} is damaged with exposed iron rods and no warning paint. {tail}",
        "Footpath paving slabs are broken and missing {loc}, forcing pedestrians onto traffic lanes. {tail}",
        "The newly laid tar road {loc} has washed away {time}, making driving unsafe at night. {tail}",
        "Road divider railings are bent and jutting into the lane {loc}. {tail}",
        "Zebra crossing markings and lane signage have faded completely {loc}. {tail}",
        "Loose construction debris and gravel left after road digging remain uncleared {loc}. {tail}",
        "Heavy trucks have damaged the concrete road edge {loc} {time}. {tail}",
        "Severe rutting and sunken patches on the arterial road {loc} slow down ambulances. {tail}",
        "A collapsed culvert slab on the street {loc} has narrowed the road to one lane. {tail}",
    ],
    "Water Supply": [
        "Tap water has not reached our lane {loc} {time}, leaving families without drinking water. {tail}",
        "Municipal water supply pressure is extremely low {loc} and stops within ten minutes. {tail}",
        "Muddy and foul-smelling water is coming through household taps {loc} {time}. {tail}",
        "An underground drinking water pipeline has burst {loc}, wasting clean water onto the street. {tail}",
        "The main valve chamber {loc} has been leaking continuously {time}. {tail}",
        "Overhead water tank supply schedule has been erratic {loc} without any prior notice. {tail}",
        "Water supply arrives only at midnight with heavy chlorine odor and sediment {loc}. {tail}",
        "Public drinking water standpost {loc} has a broken tap and no flow {time}. {tail}",
        "Rust-colored contaminated tap water started flowing into homes {loc} {time}. {tail}",
        "Water meter connection junction {loc} is damaged and flooding the meter box. {tail}",
        "Our residential block {loc} was skipped during morning municipal water distribution {time}. {tail}",
        "Emergency water tanker requested {loc} because borewell and piped supply both failed. {tail}",
    ],
    "Electricity": [
        "The streetlight pole {loc} stays completely dark {time}, creating safety hazards after sunset. {tail}",
        "Frequent unscheduled power cuts and voltage fluctuations are damaging appliances {loc} {time}. {tail}",
        "Sparks and loud crackling sounds are coming from the distribution transformer {loc}. {tail}",
        "A rusted electric pole is leaning dangerously toward houses {loc} {time}. {tail}",
        "High-mast LED floodlights {loc} have stopped working for the entire stretch. {tail}",
        "Exposed live electrical feeder box with broken door stands open {loc}. {tail}",
        "Overhead power lines are sagging very low over the street {loc} {time}. {tail}",
        "Three phase power failure has left half the colony without electricity {loc} {time}. {tail}",
        "Streetlight timer switch {loc} stays on during daytime and turns off at night. {tail}",
        "A snapped service wire is hanging near the tree branches {loc} {time}. {tail}",
        "Repeated tripping of the local substation feeder {loc} disrupts work and online classes. {tail}",
        "Burnt underground power cable junction box is emitting smoke {loc}. {tail}",
    ],
    "Sanitation": [
        "The community garbage bin {loc} has not been emptied {time} and waste is spilling everywhere. {tail}",
        "Door-to-door municipal waste collection van has not visited {loc} {time}. {tail}",
        "An open dumping spot of household trash and plastic waste has formed {loc}. {tail}",
        "Street sweeping has stopped {loc}, leaving dry leaves and litter piled along the curb. {tail}",
        "The public toilet complex {loc} has no cleaning staff and is in an unusable filthy state. {tail}",
        "A dead stray animal carcass has been lying uncollected {loc} {time}, causing unbearable stench. {tail}",
        "Commercial shops are dumping rotting vegetable waste onto the corner {loc} {time}. {tail}",
        "Broken compactor bin {loc} attracts stray cattle and scatters garbage across the lane. {tail}",
        "Segregated wet and dry waste bins {loc} were removed and never replaced. {tail}",
        "Sanitation workers have not cleared the overflowing litter drums {loc} {time}. {tail}",
        "Accumulated festival waste and disposable plates remain uncollected {loc}. {tail}",
        "Garbage collection vehicle leaks foul leachate along the route {loc} every morning. {tail}",
    ],
    "Drainage": [
        "Rainwater is overflowing from a blocked stormwater drain {loc} {time}. {tail}",
        "An uncovered manhole {loc} poses a severe fall hazard for pedestrians and vehicles. {tail}",
        "Clogged underground sewer line is backing up dirty sewage into ground-floor houses {loc}. {tail}",
        "The open roadside nullah {loc} is choked with silt and plastic, causing waterlogging {time}. {tail}",
        "Sunken manhole cover {loc} rattles loudly and leaks foul wastewater onto the pavement. {tail}",
        "Stormwater inlet gratings {loc} are completely sealed by mud, flooding the crossing. {tail}",
        "Wastewater from the main sewer chamber is stagnating in front of gates {loc} {time}. {tail}",
        "Desilting sludge removed from the drain {loc} was left on the edge and washed back in. {tail}",
        "Broken stormwater culvert slab {loc} is blocking free flow of runoff water. {tail}",
        "Sewage overflow from the inspection pit {loc} has submerged the entrance lane {time}. {tail}",
        "Blocked cross-drainage pipe {loc} causes knee-deep water accumulation after brief showers. {tail}",
        "Foul sewer gas and backflow noticed from street gully traps {loc} {time}. {tail}",
    ],
    "Public Health": [
        "The local primary health clinic {loc} has run out of basic fever and ORS medicines {time}. {tail}",
        "Heavy mosquito breeding in stagnant pools {loc} has triggered dengue and malaria cases nearby. {tail}",
        "No fogging or larvicide spraying has been carried out {loc} despite rising viral fever cases. {tail}",
        "Roadside food stalls {loc} are serving uncovered stale food causing stomach infections. {tail}",
        "Stray dog bites have increased {loc} and anti-rabies vaccination stock is unavailable at the dispensary. {tail}",
        "Biomedical waste and used syringes were found discarded behind the health center {loc}. {tail}",
        "Maternal vaccination counter {loc} remained closed during working hours {time}. {tail}",
        "Multiple children {loc} reported skin rashes and vomiting; health inspection team is needed. {tail}",
        "Municipal diagnostic lab {loc} has non-functional blood testing equipment {time}. {tail}",
        "Lack of rabies sterilization and stray dog aggression reported {loc} {time}. {tail}",
        "Pest and rodent infestation in the wholesale grain shed {loc} threatens public hygiene. {tail}",
        "Expired medicine strips were allegedly handed out at the neighborhood health camp {loc}. {tail}",
    ],
    "Others": [
        "Illegal encroachment by temporary stalls is blocking entry to the municipal park {loc}. {tail}",
        "Loud late-night DJ and construction noise {loc} continues past midnight {time}. {tail}",
        "Broken swings and rusted slides in the children's playground {loc} need replacement. {tail}",
        "Stray cattle roaming inside the enclosed public garden {loc} damage plants and scare visitors. {tail}",
        "Requesting correction of house number and owner spelling in the municipal property tax record {loc}. {tail}",
        "Application for birth certificate correction submitted at civic center {loc} is pending {time}. {tail}",
        "Fallen dry tree branches after strong winds are resting on the park boundary wall {loc}. {tail}",
        "Unauthorized commercial hoarding board installed on public land {loc} obscures visibility. {tail}",
        "Civic grievance portal password reset and citizen profile verification help needed for account {loc}. {tail}",
        "Requesting permission and status update for community hall booking {loc}. {tail}",
        "Damaged public seating benches and missing shade roof at the bus shelter {loc}. {tail}",
        "Dead street tree leaning over the boundary wall of the municipal school {loc} needs pruning. {tail}",
    ],
}

# Unique, non-templated realistic complaints (including borderline/multi-issue cases)
# so held-out evaluation tests unseen phrasing and genuine routing uncertainty.
UNIQUE_REALISTIC_COMPLAINTS: list[tuple[str, str]] = [
    ("Mud and water pooling near the bus shelter have cracked the pavement edge.", "Roads"),
    ("Cars keep hitting a sunken patch right before the flyover ramp.", "Roads"),
    ("Sidewalk tiles came loose after cable digging and elders keep tripping.", "Roads"),
    ("Paint on the pedestrian crossing near the school gate is completely gone.", "Roads"),
    ("Rainwater filled a deep crater on station road and damaged my scooter rim.", "Roads"),
    ("No drinking water came in the morning line even though neighbors got supply.", "Water Supply"),
    ("Tap water smells strongly of chlorine and carries fine brown mud.", "Water Supply"),
    ("Main supply joint near the corner shop has been gushing clean water all night.", "Water Supply"),
    ("Overhead municipal tank did not release water to block C today.", "Water Supply"),
    ("Water pressure is too weak to reach even the ground floor kitchen tap.", "Water Supply"),
    ("Whole lane went pitch dark after the pole fuse blew out last evening.", "Electricity"),
    ("Voltage keeps fluctuating wildly and already burned two ceiling fans.", "Electricity"),
    ("Transformer near the market corner is sparking loudly whenever load rises.", "Electricity"),
    ("Live service wire snapped off the pole and is hanging near the gate.", "Electricity"),
    ("Streetlights remain switched on at noon and dead after seven in the evening.", "Electricity"),
    ("Corner community bin is overflowing with rotting kitchen waste and flies.", "Sanitation"),
    ("Waste pickup auto skipped our lane for four consecutive mornings.", "Sanitation"),
    ("Public washroom near the bus stand has no cleaning and smells awful.", "Sanitation"),
    ("Shopkeepers dump wet vegetable scraps along the curb every night.", "Sanitation"),
    ("Dead dog near the park fence has not been removed since yesterday.", "Sanitation"),
    ("Stormwater culvert choked with plastic bags flooded the entire lane.", "Drainage"),
    ("Manhole cover outside the bakery is missing leaving a wide open pit.", "Drainage"),
    ("Dirty sewer water is backing up through the ground-floor bathroom drain.", "Drainage"),
    ("Open roadside nullah has not been desilted and overflows after light drizzle.", "Drainage"),
    ("Blocked gully trap sends foul wastewater across the pedestrian walkway.", "Drainage"),
    ("Neighborhood clinic has zero stock of paracetamol and ORS packets.", "Public Health"),
    ("Dengue cases are rising here because nobody sprays mosquito larvicide.", "Public Health"),
    ("Street vendors near the college serve uncovered food causing vomiting.", "Public Health"),
    ("Stray dog menace increased and dispensary lacks anti-rabies vaccine.", "Public Health"),
    ("Used medical syringes were spotted dumped behind the health sub-center.", "Public Health"),
    ("Late-night construction drilling past midnight keeps the entire block awake.", "Others"),
    ("Park swings are rusted and broken and stray cattle roam inside the lawn.", "Others"),
    ("Need spelling correction in my municipal property tax assessment notice.", "Others"),
    ("Unauthorized hoarding board blocks traffic signal view at the junction.", "Others"),
    ("Dead tree branch hangs over the school boundary wall and may snap.", "Others"),
    # Genuinely ambiguous / cross-department phrasing (tests confidence threshold!)
    ("Dirty water is collecting around the broken pavement corner near the bus stop.", "Drainage"),
    ("Dirty stagnant pool near the school gate breeds mosquitoes and smells awful.", "Public Health"),
    ("Water leaking from the roadside pipe ruined the asphalt near the market.", "Water Supply"),
    ("Overflowing corner bin and choked drain create terrible smell in the lane.", "Sanitation"),
    ("Dark unlit stretch with broken concrete slabs causes nightly accidents.", "Electricity"),
    ("Foul odor and flies around stagnant water beside the vegetable stalls.", "Sanitation"),
    ("Waterlogging after showers damaged the tar surface and blocked traffic.", "Roads"),
    ("Contaminated foul-smelling water pooling outside the local dispensary.", "Public Health"),
    ("Broken cover on the roadside chamber leaks dirty water onto the street.", "Drainage"),
    ("Rotting trash pile outside the clinic gate needs urgent removal.", "Public Health"),
    ("Pipe leakage near the electric pole has made the footpath slippery.", "Water Supply"),
    ("Streetlight outage near the open drain makes walking dangerous at night.", "Electricity"),
    ("Stormwater overflow washed gravel across the main lane and footpath.", "Drainage"),
    ("Unclean wet corner behind the bus stand attracts stray dogs and mosquitoes.", "Sanitation"),
    ("Please inspect the damaged utility fixture and broken bench near the park.", "Others"),
    ("Residents are facing foul smell and stagnant water since last Friday.", "Drainage"),
    ("Urgent civic repair needed near Ward 4 junction due to dark wet road.", "Roads"),
    ("Supply disruption and unclean surroundings reported near the health center.", "Water Supply"),
    ("Blocked side channel has ruined the road edge along the main bazaar.", "Roads"),
    ("Garbage dumped inside the open roadside channel blocks rainwater flow.", "Drainage"),
    ("Broken streetlight pole fell across the footpath beside the corner shop.", "Electricity"),
    ("Foul wastewater near the primary school causes fever among children.", "Public Health"),
    ("Leaking valve pit near the community bin floods the parking space.", "Water Supply"),
    ("Noisy evening encroachment by temporary carts blocks the side lane.", "Others"),
    ("Pothole filled with stagnant sewer water outside the market entrance.", "Roads"),
    ("Dead animal near the open nullah creates severe health hazard.", "Sanitation"),
    ("Mosquito breeding in the flooded construction pit near block B.", "Public Health"),
    ("Civic portal grievance regarding poor maintenance near the park gate.", "Others"),
]


def generate_dataset(output_dir: Path, seed: int = 42) -> tuple[Path, Path]:
    rng = random.Random(seed)
    output_dir.mkdir(parents=True, exist_ok=True)

    # Slight realistic imbalance across departments
    target_counts = {
        "Roads": 210,
        "Water Supply": 195,
        "Electricity": 185,
        "Sanitation": 180,
        "Drainage": 175,
        "Public Health": 150,
        "Others": 140,
    }

    records: list[dict[str, str]] = []
    seen_normalized: set[str] = set()
    base_time = datetime(2026, 9, 1, 8, 0, tzinfo=timezone.utc)
    counter = 1

    # Add unique one-off realistic & borderline records first
    for text, dept in UNIQUE_REALISTIC_COMPLAINTS:
        norm = preprocess_text(text)
        if not norm or norm in seen_normalized:
            continue
        seen_normalized.add(norm)
        records.append(
            {
                "complaint_id": f"DATA-{counter:04d}",
                "complaint_text": text,
                "department_label": dept,
                "area_or_ward": rng.choice(WARDS),
                "created_at": (base_time + timedelta(hours=counter * 2)).isoformat(),
                "source_channel": rng.choice(CHANNELS),
                "label_status": "reviewed",
            }
        )
        counter += 1

    for dept in DEPARTMENTS:
        templates = DEPARTMENT_SCENARIOS[dept]
        target = target_counts[dept]
        dept_count = sum(1 for r in records if r["department_label"] == dept)
        attempts = 0
        while dept_count < target and attempts < target * 20:
            attempts += 1
            tpl = rng.choice(templates)
            loc = rng.choice(LOCATIONS)
            time_p = rng.choice(TIME_PHRASES)
            tail = rng.choice(URGENCY_TAILS)
            text = tpl.format(loc=loc, time=time_p, tail=tail).strip()
            text = " ".join(text.split())

            # Inject mild realistic phrasing variations
            if rng.random() < 0.25:
                prefix = rng.choice(
                    [
                        "Urgent:",
                        "Complaint regarding civic issue:",
                        "Please look into this:",
                        "Resident report:",
                        "Issue noticed:",
                    ]
                )
                text = f"{prefix} {text}"

            norm = preprocess_text(text)
            if not norm or norm in seen_normalized:
                continue
            seen_normalized.add(norm)

            records.append(
                {
                    "complaint_id": f"DATA-{counter:04d}",
                    "complaint_text": text,
                    "department_label": dept,
                    "area_or_ward": rng.choice(WARDS),
                    "created_at": (base_time + timedelta(hours=counter * 2, minutes=rng.randint(0, 59))).isoformat(),
                    "source_channel": rng.choice(CHANNELS),
                    "label_status": "reviewed",
                }
            )
            counter += 1
            dept_count += 1

    rng.shuffle(records)

    csv_path = output_dir / "grievances_dataset.csv"
    fieldnames = [
        "complaint_id",
        "complaint_text",
        "department_label",
        "area_or_ward",
        "created_at",
        "source_channel",
        "label_status",
    ]
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(records)

    class_counts = {
        dept: sum(1 for r in records if r["department_label"] == dept)
        for dept in DEPARTMENTS
    }

    dataset_card = {
        "dataset_name": "Civic Grievance Academic Demonstrator Dataset (Team 11)",
        "version": "1.0.0",
        "seed": seed,
        "total_records": len(records),
        "departments": DEPARTMENTS,
        "class_distribution": class_counts,
        "language": "English",
        "deduplication_policy": "Exact duplicates removed after lowercase/alphanumeric/stopword normalization.",
        "pii_policy": "Synthetic/curated civic descriptions with no personal names, phones, emails, or IDs.",
        "provenance_note": (
            "Curated synthetic academic benchmark aligned to the seven-department taxonomy in "
            "Public_Grievance_Auto_Routing_System_Report_Draft 1.docx (Section 2.3 & Appendix D). "
            "Not live CPGRAMS citizen records."
        ),
        "fields": fieldnames,
    }

    card_path = output_dir / "dataset_card.json"
    card_path.write_text(json.dumps(dataset_card, indent=2), encoding="utf-8")
    return csv_path, card_path


if __name__ == "__main__":
    root = Path(__file__).resolve().parent.parent
    csv_file, card_file = generate_dataset(root / "data")
    print(f"Generated dataset: {csv_file}")
    print(f"Generated dataset card: {card_file}")
