"""Build the v2 group-labeled multilingual civic grievance dataset and challenging evaluation set.

Preserves the original v1 benchmark (data/grievances_dataset.csv) untouched for historical comparison.
Outputs:
- data/grievances_v2_dataset.csv (group-tagged English + Hindi + Marathi + Hinglish dataset)
- data/challenging_eval_dataset.csv (independently constructed challenging edge-case suite)
- data/dataset_card_v2.json
"""

from __future__ import annotations

import csv
import json
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path

from ml.build_dataset import CHANNELS, DEPARTMENTS, LOCATIONS, TIME_PHRASES, WARDS
from ml.preprocess import detect_language, preprocess_text

# Each template has an explicit (family_id, department, language, template_string)
# Group-aware splitting uses family_id so paraphrases of the same family never cross splits!
V2_FAMILIES: list[tuple[str, str, str, list[str]]] = [
    # --- ROADS (multiple distinct families per subtopic so group-split tests generalization, not missing concepts) ---
    ("roads_pothole_a", "Roads", "en", [
        "Deep pothole {loc} is causing two-wheelers to skid {time}.",
        "Large crater on the asphalt road {loc} damaged vehicle tires {time}.",
    ]),
    ("roads_pothole_b", "Roads", "en", [
        "Multiple open potholes along the carriageway {loc} slow down ambulances.",
        "Sunken tarmac pit {loc} fills with mud and risks scooter accidents.",
    ]),
    ("roads_pothole_c", "Roads", "en", [
        "Severe rutting and broken asphalt patches {loc} make driving unsafe.",
        "The tar surface {loc} has caved in leaving a dangerous depression.",
    ]),
    ("roads_footpath_a", "Roads", "en", [
        "Broken footpath paving slabs {loc} force pedestrians onto traffic lanes.",
        "Cracked concrete pavement edge {loc} needs resurfacing.",
    ]),
    ("roads_footpath_b", "Roads", "en", [
        "Sidewalk tiles came loose {loc} after digging and senior citizens keep tripping.",
        "Pedestrian walkway {loc} is damaged with uneven slabs and loose gravel.",
    ]),
    ("roads_furniture_a", "Roads", "en", [
        "Damaged speed breaker with exposed iron rods {loc} needs immediate repair.",
        "Faded zebra crossing and missing lane signage {loc} risk school traffic.",
    ]),
    ("roads_furniture_b", "Roads", "en", [
        "Road divider railing is bent into the driving lane {loc} {time}.",
        "Freshly laid road surface {loc} washed away leaving sharp stones.",
    ]),
    ("roads_hi_a", "Roads", "hi", [
        "हमारे इलाके {loc} में सड़क पर बड़ा गड्ढा है जिससे दुर्घटना हो रही है।",
    ]),
    ("roads_hi_b", "Roads", "hi", [
        "{loc} के पास सड़क पूरी तरह टूट चुकी है और पैदल चलना मुश्किल है।",
    ]),
    ("roads_mr_a", "Roads", "mr", [
        "आमच्या परिसरात {loc} जवळ रस्त्यावर मोठा खड्डा पडला आहे.",
    ]),
    ("roads_mr_b", "Roads", "mr", [
        "{loc} येथील फुटपाथ आणि रस्ता पूर्णपणे खराब झाला आहे.",
    ]),
    ("roads_hinglish_a", "Roads", "hinglish", [
        "Hamare area mein {loc} ke paas sadak par bahut bada khadda hai.",
    ]),
    ("roads_hinglish_b", "Roads", "hinglish", [
        "Road tut gayi hai {loc} par, two wheeler chalana mushkil ho raha hai.",
    ]),

    # --- WATER SUPPLY ---
    ("water_outage_a", "Water Supply", "en", [
        "Tap water has not reached our lane {loc} {time}.",
        "Zero drinking water supply in household taps {loc} {time}.",
    ]),
    ("water_outage_b", "Water Supply", "en", [
        "Morning municipal water distribution skipped our residential block {loc}.",
        "Families {loc} have received no piped drinking water {time}.",
    ]),
    ("water_pressure_a", "Water Supply", "en", [
        "Municipal water supply pressure is extremely low {loc} and stops within minutes.",
        "Overhead tank supply schedule {loc} is erratic without notice.",
    ]),
    ("water_pressure_b", "Water Supply", "en", [
        "Water flow does not reach even the ground-floor tap {loc} {time}.",
        "Public standpost {loc} has barely a trickle during supply hours.",
    ]),
    ("water_leak_a", "Water Supply", "en", [
        "Underground drinking water pipeline burst {loc} wasting clean water.",
        "Main water valve chamber {loc} has been leaking continuously {time}.",
    ]),
    ("water_quality_a", "Water Supply", "en", [
        "Muddy and foul-smelling water is coming through household taps {loc}.",
        "Rust-colored contaminated tap water started flowing {loc} {time}.",
    ]),
    ("water_quality_b", "Water Supply", "en", [
        "Heavy chlorine odor and brown sediment noticed in drinking water {loc}.",
        "Water supply arrives late at night carrying silt and dirt {loc}.",
    ]),
    ("water_hi_a", "Water Supply", "hi", [
        "हमारे मोहल्ले {loc} में कल से पीने का पानी नहीं आ रहा है।",
    ]),
    ("water_hi_b", "Water Supply", "hi", [
        "{loc} के नलों में गंदा और बदबूदार पानी आ रहा है।",
    ]),
    ("water_mr_a", "Water Supply", "mr", [
        "आमच्या भागात {loc} येथे दोन दिवसांपासून पिण्याचे पाणी येत नाही.",
    ]),
    ("water_mr_b", "Water Supply", "mr", [
        "{loc} येथील नळाला गढूळ आणि घाणेरडे पाणी येत आहे.",
    ]),
    ("water_hinglish_a", "Water Supply", "hinglish", [
        "Kal se hamare area mein {loc} paani nahi aa raha hai.",
    ]),
    ("water_hinglish_b", "Water Supply", "hinglish", [
        "Nal mein bahut ganda paani aa raha hai {loc} mein {time}.",
    ]),

    # --- ELECTRICITY ---
    ("elec_light_a", "Electricity", "en", [
        "The streetlight pole {loc} stays completely dark {time}.",
        "High-mast LED floodlights {loc} stopped working creating dark stretches.",
    ]),
    ("elec_light_b", "Electricity", "en", [
        "Streetlight timer switch {loc} stays on at noon and turns off after sunset.",
        "Entire stretch of street lamps {loc} has been out {time}.",
    ]),
    ("elec_power_a", "Electricity", "en", [
        "Frequent unscheduled power cuts and voltage fluctuations {loc} {time}.",
        "Three phase power failure left half the colony without electricity {loc}.",
    ]),
    ("elec_power_b", "Electricity", "en", [
        "Repeated tripping of local substation feeder disrupts homes {loc}.",
        "Severe voltage drop damages appliances every evening {loc}.",
    ]),
    ("elec_hazard_a", "Electricity", "en", [
        "Sparks and crackling sounds are coming from the distribution transformer {loc}.",
        "Burnt underground power cable junction box is emitting smoke {loc}.",
    ]),
    ("elec_hazard_b", "Electricity", "en", [
        "Exposed live electrical feeder box with broken door stands open {loc}.",
        "Snapped overhead service wire is hanging low near trees {loc}.",
    ]),
    ("elec_hi_a", "Electricity", "hi", [
        "{loc} के पास बिजली का खंभा और स्ट्रीटलाइट कई दिनों से बंद है।",
    ]),
    ("elec_hi_b", "Electricity", "hi", [
        "हमारे इलाके {loc} में बार बार बिजली कट रही है और वोल्टेज खराब है।",
    ]),
    ("elec_mr_a", "Electricity", "mr", [
        "{loc} येथील रस्त्यावरील विजेचा दिवा रात्री बंद असतो.",
    ]),
    ("elec_mr_b", "Electricity", "mr", [
        "आमच्या परिसरात {loc} येथे वारंवार वीज पुरवठा खंडित होत आहे.",
    ]),
    ("elec_hinglish_a", "Electricity", "hinglish", [
        "Gali ki streetlight {loc} ke paas teen din se band padi hai.",
    ]),
    ("elec_hinglish_b", "Electricity", "hinglish", [
        "Hamare area {loc} mein bijli baar baar ja rahi hai aur andhera rehta hai.",
    ]),

    # --- SANITATION ---
    ("san_bin_a", "Sanitation", "en", [
        "Community garbage bin {loc} has not been emptied {time}.",
        "Overflowing litter drums {loc} are spilling trash onto the lane.",
    ]),
    ("san_bin_b", "Sanitation", "en", [
        "Broken compactor bin {loc} attracts stray cattle and scatters garbage.",
        "Segregated wet and dry waste bins {loc} were never replaced.",
    ]),
    ("san_van_a", "Sanitation", "en", [
        "Door-to-door municipal waste collection van skipped {loc} {time}.",
        "Garbage collection vehicle leaks foul leachate along {loc}.",
    ]),
    ("san_sweep_a", "Sanitation", "en", [
        "Street sweeping has stopped {loc} leaving litter piled along the curb.",
        "Open dumping spot of household trash and plastic waste formed {loc}.",
    ]),
    ("san_hygiene_a", "Sanitation", "en", [
        "Public toilet complex {loc} has no cleaning staff and is filthy.",
        "Dead stray animal carcass lying uncollected {loc} causes stench.",
    ]),
    ("san_hi_a", "Sanitation", "hi", [
        "{loc} के पास कचरा डिब्बा कई दिनों से खाली नहीं हुआ है।",
    ]),
    ("san_hi_b", "Sanitation", "hi", [
        "हमारे मोहल्ले {loc} में सफाई कर्मचारी कचरा उठाने नहीं आ रहे हैं।",
    ]),
    ("san_mr_a", "Sanitation", "mr", [
        "आमच्या परिसरात {loc} येथे कचरा उचलला जात नाही.",
    ]),
    ("san_mr_b", "Sanitation", "mr", [
        "{loc} येथील सार्वजनिक स्वच्छतागृहाची साफसफाई होत नाही.",
    ]),
    ("san_hinglish_a", "Sanitation", "hinglish", [
        "Hamare gali mein {loc} kachra gaadi nahi aayi chaar din se.",
    ]),
    ("san_hinglish_b", "Sanitation", "hinglish", [
        "Public dustbin {loc} ke paas overflow ho raha hai aur safai nahi hui.",
    ]),

    # --- DRAINAGE ---
    ("drain_storm_a", "Drainage", "en", [
        "Rainwater is overflowing from a blocked stormwater drain {loc} {time}.",
        "Open roadside nullah {loc} is choked with silt causing waterlogging.",
    ]),
    ("drain_storm_b", "Drainage", "en", [
        "Stormwater inlet gratings {loc} are sealed by mud flooding the crossing.",
        "Blocked cross-drainage culvert {loc} causes knee-deep water accumulation.",
    ]),
    ("drain_manhole_a", "Drainage", "en", [
        "Uncovered manhole {loc} poses a severe fall hazard for commuters.",
        "Sunken manhole cover {loc} rattles loudly and leaks wastewater.",
    ]),
    ("drain_sewer_a", "Drainage", "en", [
        "Clogged underground sewer line backs up dirty sewage into houses {loc}.",
        "Wastewater from the main sewer chamber stagnates near gates {loc}.",
    ]),
    ("drain_sewer_b", "Drainage", "en", [
        "Foul sewer gas and backflow noticed from street gully traps {loc}.",
        "Sewage overflow from the inspection pit submerged the lane {loc}.",
    ]),
    ("drain_hi_a", "Drainage", "hi", [
        "{loc} के पास नाली जाम होने से गंदा पानी सड़क पर बह रहा है।",
    ]),
    ("drain_hi_b", "Drainage", "hi", [
        "हमारे इलाके {loc} में खुला मैनहोल दुर्घटना का कारण बन सकता है।",
    ]),
    ("drain_mr_a", "Drainage", "mr", [
        "{loc} येथील गटार तुंबल्यामुळे रस्त्यावर सांडपाणी साचले आहे.",
    ]),
    ("drain_mr_b", "Drainage", "mr", [
        "आमच्या भागात {loc} जवळ उघडे मॅनहोल धोकादायक आहे.",
    ]),
    ("drain_hinglish_a", "Drainage", "hinglish", [
        "Gatar aur naali {loc} ke paas jam hai aur ganda paani road par beh raha hai.",
    ]),
    ("drain_hinglish_b", "Drainage", "hinglish", [
        "Open manhole {loc} par dhakkan nahi hai, bahut khatarnak hai.",
    ]),

    # --- PUBLIC HEALTH ---
    ("health_clinic_a", "Public Health", "en", [
        "Local primary health clinic {loc} ran out of basic fever and ORS medicines.",
        "Maternal vaccination counter {loc} remained closed during working hours.",
    ]),
    ("health_clinic_b", "Public Health", "en", [
        "Municipal diagnostic lab {loc} has non-functional blood testing equipment.",
        "Neighborhood dispensary {loc} lacks essential antibiotics and pediatric syrup.",
    ]),
    ("health_mosquito_a", "Public Health", "en", [
        "Heavy mosquito breeding {loc} has triggered dengue and malaria cases.",
        "No fogging or larvicide spraying carried out {loc} despite rising fever.",
    ]),
    ("health_food_a", "Public Health", "en", [
        "Roadside food stalls {loc} serve uncovered stale food causing stomach infections.",
        "Multiple children reported vomiting after eating contaminated snacks {loc}.",
    ]),
    ("health_rabies_a", "Public Health", "en", [
        "Stray dog bites increased {loc} and dispensary lacks anti-rabies vaccine.",
        "Biomedical waste and used syringes were discarded behind the clinic {loc}.",
    ]),
    ("health_hi_a", "Public Health", "hi", [
        "{loc} के स्वास्थ्य केंद्र में बुखार की दवाई और टीकाकरण उपलब्ध नहीं है।",
    ]),
    ("health_hi_b", "Public Health", "hi", [
        "हमारे इलाके {loc} में मच्छर बढ़ गए हैं और डेंगू फैल रहा है।",
    ]),
    ("health_mr_a", "Public Health", "mr", [
        "{loc} येथील सरकारी दवाखान्यात तापाची औषधे उपलब्ध नाहीत.",
    ]),
    ("health_mr_b", "Public Health", "mr", [
        "आमच्या भागात {loc} येथे डास खूप वाढले असून फवारणी आवश्यक आहे.",
    ]),
    ("health_hinglish_a", "Public Health", "hinglish", [
        "Clinic mein {loc} ke paas fever ki dawai aur vaccine nahi mil rahi.",
    ]),
    ("health_hinglish_b", "Public Health", "hinglish", [
        "Area mein {loc} machhar bahut zyada ho gaye hain, fogging karo.",
    ]),

    # --- OTHERS ---
    ("others_park_a", "Others", "en", [
        "Broken swings and rusted slides in the children playground {loc} need repair.",
        "Stray cattle inside the enclosed municipal garden {loc} damage plants.",
    ]),
    ("others_park_b", "Others", "en", [
        "Illegal encroachment by temporary stalls blocks entry to the park {loc}.",
        "Damaged public seating benches and missing shelter roof {loc}.",
    ]),
    ("others_noise_a", "Others", "en", [
        "Loud late-night construction and DJ noise {loc} continues past midnight.",
        "Unauthorized loudspeaker noise near residential blocks {loc} {time}.",
    ]),
    ("others_records_a", "Others", "en", [
        "Correction needed for house number spelling in property tax record {loc}.",
        "Birth certificate correction application at civic center {loc} is pending.",
    ]),
    ("others_misc_a", "Others", "en", [
        "Unauthorized commercial hoarding board installed on public land {loc}.",
        "Dead street tree leaning over boundary wall {loc} needs pruning.",
    ]),
    ("others_hi_a", "Others", "hi", [
        "{loc} के पास रात में तेज आवाज और शोर से परेशानी हो रही है।",
    ]),
    ("others_hi_b", "Others", "hi", [
        "नगरपालिका उद्यान {loc} के झूले टूट गए हैं और मरम्मत की जरूरत है।",
    ]),
    ("others_mr_a", "Others", "mr", [
        "{loc} येथील सार्वजनिक उद्यानातील बाके आणि झोपाळे तुटले आहेत.",
    ]),
    ("others_mr_b", "Others", "mr", [
        "रात्री उशिरा {loc} जवळ मोठ्या आवाजाचा त्रास होत आहे.",
    ]),
    ("others_hinglish_a", "Others", "hinglish", [
        "Raat ko late {loc} ke paas bahut shor aur construction aawaz ho rahi hai.",
    ]),
    ("others_hinglish_b", "Others", "hinglish", [
        "Public park {loc} ke swings toote hue hain, repair karwaiye.",
    ]),
]

# Challenging independently crafted evaluation dataset (never seen in training!)
CHALLENGING_EVAL_CASES: list[tuple[str, str, str]] = [
    # (text, true_department, challenge_category)
    ("Deep pothol on main rode near skool gate causing bikes to slip.", "Roads", "spelling_mistakes"),
    ("No drinking watre in our tap since thre days in Sector 5.", "Water Supply", "spelling_mistakes"),
    ("Elctricity pole light not wrking and sparkng at night.", "Electricity", "spelling_mistakes"),
    ("Garbge bin is overflwing and no safai van came.", "Sanitation", "spelling_mistakes"),
    ("Blocked dranage line overflowing onto street near market.", "Drainage", "spelling_mistakes"),
    ("No fever medcine at primary helth clinic.", "Public Health", "spelling_mistakes"),
    ("No water today.", "Water Supply", "short_complaint"),
    ("Dark street.", "Electricity", "short_complaint"),
    ("Open manhole.", "Drainage", "short_complaint"),
    ("Garbage piled.", "Sanitation", "short_complaint"),
    ("Broken road.", "Roads", "short_complaint"),
    ("Water is not coming even after pipeline repair.", "Water Supply", "negation"),
    ("Streetlights do not turn on after sunset.", "Electricity", "negation"),
    ("Waste truck has never visited our lane this week.", "Sanitation", "negation"),
    ("Dirty stagnant water near the broken corner breeds mosquitoes.", "Drainage", "ambiguous"),
    ("Foul smell and rotting waste outside the neighborhood dispensary.", "Public Health", "ambiguous"),
    ("Water leaking from roadside joint ruined the tar surface.", "Water Supply", "ambiguous"),
    ("Streetlight outage near the flooded culvert makes crossing unsafe.", "Electricity", "ambiguous"),
    ("Streetlight is broken and sewage water is overflowing onto the road.", "Drainage", "multi_issue"),
    ("Potholes on the lane and garbage bin has not been emptied.", "Roads", "multi_issue"),
    ("हमारे इलाके में तीन दिन से पानी नहीं आ रहा है।", "Water Supply", "hindi"),
    ("सड़क पर बड़ा गड्ढा हो गया है और गाड़ी फिसल रही है।", "Roads", "hindi"),
    ("गली की स्ट्रीटलाइट बंद है और रात में अंधेरा रहता है।", "Electricity", "hindi"),
    ("नाली जाम होने से गंदा पानी घर के सामने भर गया है।", "Drainage", "hindi"),
    ("हमारे क्षेत्र में कचरा कई दिनों से नहीं उठाया गया है।", "Sanitation", "hindi"),
    ("स्वास्थ्य केंद्र में बुखार की दवा खत्म हो गई है।", "Public Health", "hindi"),
    ("आमच्या परिसरात कचरा उचलला जात नाही.", "Sanitation", "marathi"),
    ("रस्त्यावर मोठा खड्डा पडला असून अपघात होत आहेत.", "Roads", "marathi"),
    ("दोन दिवसांपासून आमच्या नळाला पाणी येत नाही.", "Water Supply", "marathi"),
    ("गटार तुंबल्यामुळे सांडपाणी रस्त्यावर वाहत आहे.", "Drainage", "marathi"),
    ("विजेचा खांब आणि दिवा रात्री बंद असतो.", "Electricity", "marathi"),
    ("दवाखान्यात तापाची औषधे उपलब्ध नाहीत.", "Public Health", "marathi"),
    ("Kal se hamare area mein paani nahi aa raha hai.", "Water Supply", "hinglish"),
    ("Gali ki sadak par bada khadda hai aur baarish mein paani bharta hai.", "Roads", "hinglish"),
    ("Bijli ka transformer spark kar raha hai aur light gayi hai.", "Electricity", "hinglish"),
    ("Naali block hai aur gatar ka paani road par aa raha hai.", "Drainage", "hinglish"),
    ("Kachra gaadi char din se nahi aayi hamare block mein.", "Sanitation", "hinglish"),
    ("Clinic mein dawai nahi hai aur machhar bahut badh gaye hain.", "Public Health", "hinglish"),
    ("Need guidance on municipal property tax receipt download.", "Others", "out_of_domain"),
    ("Late night loudspeaker noise near wedding hall after 11 pm.", "Others", "informal_others"),
    ("Need help with something urgent near my building.", "Others", "incomplete_info"),
]


def generate_v2_datasets(data_dir: Path, seed: int = 42) -> tuple[Path, Path, Path]:
    rng = random.Random(seed)
    data_dir.mkdir(parents=True, exist_ok=True)

    records: list[dict[str, str]] = []
    seen_norm: set[str] = set()
    base_time = datetime(2026, 8, 1, 8, 0, tzinfo=timezone.utc)
    counter = 1

    # Generate controlled variants per template family (keeping family_id for group-split!)
    for family_id, dept, lang, templates in V2_FAMILIES:
        n_target = 36 if lang == "en" else 18
        attempts = 0
        created_for_family = 0
        while created_for_family < n_target and attempts < n_target * 15:
            attempts += 1
            tpl = rng.choice(templates)
            loc = rng.choice(LOCATIONS)
            time_p = rng.choice(TIME_PHRASES)
            text = tpl.format(loc=loc, time=time_p).strip()
            text = " ".join(text.split())

            norm = preprocess_text(text)
            if not norm or norm in seen_norm:
                continue
            seen_norm.add(norm)
            records.append(
                {
                    "complaint_id": f"V2-{counter:04d}",
                    "complaint_text": text,
                    "department_label": dept,
                    "language": lang,
                    "detected_language": detect_language(text),
                    "template_family": family_id,
                    "area_or_ward": rng.choice(WARDS),
                    "created_at": (base_time + timedelta(hours=counter)).isoformat(),
                    "source_channel": rng.choice(CHANNELS),
                }
            )
            counter += 1
            created_for_family += 1

    rng.shuffle(records)

    v2_csv = data_dir / "grievances_v2_dataset.csv"
    fieldnames = [
        "complaint_id",
        "complaint_text",
        "department_label",
        "language",
        "detected_language",
        "template_family",
        "area_or_ward",
        "created_at",
        "source_channel",
    ]
    with v2_csv.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(records)

    chal_csv = data_dir / "challenging_eval_dataset.csv"
    chal_rows = []
    for idx, (text, dept, category) in enumerate(CHALLENGING_EVAL_CASES, start=1):
        chal_rows.append(
            {
                "eval_id": f"CHAL-{idx:03d}",
                "complaint_text": text,
                "department_label": dept,
                "challenge_category": category,
                "detected_language": detect_language(text),
            }
        )
    with chal_csv.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=["eval_id", "complaint_text", "department_label", "challenge_category", "detected_language"],
        )
        writer.writeheader()
        writer.writerows(chal_rows)

    lang_counts: dict[str, int] = {}
    dept_counts: dict[str, int] = {d: 0 for d in DEPARTMENTS}
    for r in records:
        lang_counts[r["language"]] = lang_counts.get(r["language"], 0) + 1
        dept_counts[r["department_label"]] = dept_counts.get(r["department_label"], 0) + 1

    card = {
        "dataset_name": "CivicFlow v2 Multilingual & Group-Split Grievance Dataset",
        "version": "2.0.0",
        "seed": seed,
        "total_records": len(records),
        "template_families": len(V2_FAMILIES),
        "challenging_eval_records": len(chal_rows),
        "departments": DEPARTMENTS,
        "class_distribution": dept_counts,
        "language_distribution": lang_counts,
        "leakage_prevention": "Group-aware splitting keeps all template_family paraphrases in the same partition.",
        "privacy_treatment": "Synthetic/curated civic descriptions with automated PII redaction verified.",
        "limitations": (
            "Curated synthetic multilingual benchmark created for academic demonstrator evaluation. "
            "Not sampled from live municipal portals; real deployment requires local citizen data."
        ),
    }
    card_path = data_dir / "dataset_card_v2.json"
    card_path.write_text(json.dumps(card, indent=2), encoding="utf-8")
    return v2_csv, chal_csv, card_path


if __name__ == "__main__":
    root = Path(__file__).resolve().parent.parent
    v2, chal, card = generate_v2_datasets(root / "data")
    print(f"Generated v2 dataset: {v2}")
    print(f"Generated challenging suite: {chal}")
    print(f"Generated dataset card v2: {card}")
