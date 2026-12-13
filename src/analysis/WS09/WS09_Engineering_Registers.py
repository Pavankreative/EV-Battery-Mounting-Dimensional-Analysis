"""Build traceable WS-09 study, methods and engineering registers from sealed records."""
import argparse,csv,json,math,sys,shutil
from pathlib import Path
import numpy as np
from openpyxl import load_workbook
import WS09_Functional_Allocation as model
from WS09_Budget import LEGACY_R, YAW

RELEASE="NOT RELEASE-READY"
OPEN="OPEN — design authority"
def write(out,name,header,rows):
    with (out/(name+".csv")).open("w",newline="",encoding="utf-8") as f:
        w=csv.writer(f);w.writerow(header.split("|"));w.writerows(rows)
def extract(ws,sheet,first):
    rows=list(ws[sheet].values);i=next(i for i,r in enumerate(rows) if first in r)
    j=rows[i].index(first);return [[c for c in r[j:]] for r in rows[i+1:] if r[j] is not None]
def proof_corner(out,g,opts):
    p=(.109,0.,-.000345);rows=[]
    for o in opts:
        if o["option"]=="D": cr,tr=-o["matched_vector_max_mm"]/2,o["matched_vector_max_mm"]/2
        else: cr,tr=-min(.135,o["receiver_radius_mm"]),min(.135,o["tray_radius_mm"])
        raw={"C-B3-X":cr,"T-B3-X":tr,"H-B3-X":-.0015,"H-B3-Y":.0015,"C-P1-D":-.010,"C-P2-D":-.010,
             "T-P1-D":.012,"T-P2-W":.012,"T-B3-D":-.016,"T-B3-F":-.002}
        parts=g.Parts(raw);q=g.anchored(parts,*p);m=[g.passage(parts,q,j) for j in ("P1","P2","B3")]
        rows.append([o["option"],*p,*[v["lo"] for v in m[:2]],m[2]["lo"],m[2]["hi"],
         "COUNTEREXAMPLE" if m[2]["hi"]<.2 and min(v["lo"] for v in m[:2])>5e-10 else "REACHABLE DIAGNOSTIC",
         json.dumps(raw,sort_keys=True)])
    write(out,"corner_witnesses","option|du_mm|dv_mm|yaw_rad|P1_lo_mm|P2_lo_mm|B3_lo_mm|B3_hi_mm|finding|nonzero_primitives",rows)

def build(args):
    out=args.out;out.mkdir(parents=True,exist_ok=True);model.activate(args.ws08);g=model.geo
    B=json.loads((out/"uniform_budget.json").read_text());b,opts=B["budget"],B["options"];a=opts[0]
    num=lambda key:b[key];clock=b["clock_C"]+b["clock_T"];head=b["available"]-clock-a["bridge_allowance_mm"]-.062
    proof_corner(out,g,opts)
    ws=load_workbook(args.ws03,read_only=True,data_only=True)
    opens=extract(ws,"Open items","Item ID");sr=extract(ws,"Standard review","Check ID")
    write(out,"open_evidence","id|definition|disposition|working_decision|closure_evidence|release_consequence|status",[(r[:6]+["OPEN"]) for r in opens])
    write(out,"standard_review","id|topic|WS03_working_interpretation|licensed_check|release_gate",[(r[:4]+[RELEASE]) for r in sr])
    shutil.copyfile(args.ws08/"results/sensitivity.csv",out/"WS08_matched_sensitivity.csv")
    sens=[r for r in model.read(args.ws08/"results/sensitivity.csv") if r["group"]=="ALL"]
    S={r["case"]:r for r in sens}
    # One variable is never charged again through its dependent guide or pose.
    terms=[
    ("G","Guide-constrained rigid motion","CR-PIN-1/2; TR-ROUND; TR-SLOT-S","C/T-P1/P2 form, size, slope; C/T-PITCH-X/Y","coupled disk and transverse strip","guide_motion","128/256 yaw refinement; retain actual P1 and P2 feasibility","M12; finite pin/slot scans","Recompute the closed yaw/slab maximum for any wider nuisance input."),
    ("HX","Common-height transfer along receiver/guide slopes","CR-SEAT-*; TR-PAD-*; P1/B3","C/T-SEAT-Z0; C/T-S1-Z; C-P1/B3-SX/SY","h times slope difference","registration_height","0.05 mm + seat-1 lever times attitude caps","M12 + M05; seat survey","Shared per-part levels cancel from attitude and enter the height lever."),
    ("P","Projection of tilt block","CR-SEAT-*; TR-PAD-*; CR-REC-3","C/T-S1..3-Z; C/T-S1..3-X/Y; C-B3-SX/SY","operator-norm remainder","tilt_block","4 t² + |s|t, with t ≤ 0.000640","M12 independent seating","Bound includes tilt acting on arm, receiver intercept, hardware and translation."),
    ("AR","Receiver plus relative seating angle through H","CR-REC-3","C-B3-SX/SY; seat orientation; T-FLG-F","H times upper bound on projected receiver slope","receiver_depth","|pC| ≤ 0.000424265 mm/mm; H ≤ 8.04 mm","M05 and M12; two heights or more","One-source slope slacks apply only to this loss term. Recompute tilt and shank factors for changed axes."),
    ("AT","Bore axis through H","TR-BORE-3","T-B3-SX/SY; T-FLG-F","H times bore slope norm","bore_depth","|pT| ≤ 0.000424265 mm/mm; H ≤ 8.04 mm","M04 local sections","Full-depth evaluation uses a signed vector difference, not two physical tilts in the same direction."),
    ("B","Bore reference size loss","TR-BORE-3","T-B3-D","half diametral undersize","bore_size","Ø9.000; DTE range 8.984–9.016 mm","M04 approved size operator","Standalone extra diameter loss is twice radial slack, subject to the same geometry model."),
    ("F","Inward bore form","TR-BORE-3","T-B3-F","two-lobe amplitude in mm radial","bore_form","|f| ≤ 0.002 mm","M04 traced raw scan and residual profile","A general chipped, burred or lobed surface needs qualified inspection coverage."),
    ("E","Shank intercept eccentricity","BL-THR-3","H-B3-X/Y","Euclidean worst radius","hardware","±0.0015 mm on each axis","M05 qualify paired shank/threads","Fixed envelope in the accepted model; actual hardware evidence open."),
    ("K","Inclined shank expansion","BL-THR-3; CR-REC-3","C-B3-SX/SY; seat angles","(4 + 0.20) (kmax − 1)","shank_projection","Ø8.00 service envelope; kmax ≥ 1","M05 measure OD at working span","For bolt diameter growth use kmax times half the diametral increase."),
    ("NC","Floating-point enclosure","Model","numerical","explicit outward guard","FLOAT_GUARD","10⁻⁸ mm additional margin","Independent replay","Computational debit."),
    ("CC","Cradle clock transferred from P2","CR-PIN-1/2","C-PITCH-X/Y","axis clock lever B3","clock_C","(|b| + 0.136)·0.004/(300 − 0.025)","M12 observed P2 and fixture registration","Study transformation from a datum-aligned zone to model coordinates."),
    ("TC","Tray clock transferred from P2","TR-ROUND; TR-SLOT-S","T-PITCH-X/Y","axis clock lever B3","clock_T","Same nominal pitch; separate actual component frame","M12 straight-side simulator transfer","Do not treat common production fixtures as a shared exact datum.")]
    rows=[]
    for code,name,feature,prim,op,key,raw,method,remark in terms:
        charge=b[key]
        rows.append([code,name,feature,prim,raw,op,charge,charge+head,"mm radial support loss",method,remark])
    rows+= [
     ["BR","Physical datum-to-model transfer allowance","A/B/C and D/E/F","unqualified bridge", "0.007 mm radial pair allowance","rounded-down 10% of post-clock residual",a["bridge_allowance_mm"],a["bridge_allowance_mm"]+head,"mm radial support loss","M12 separate bias, transfer and uncertainty","Conditional design interface. Physical conformance to this bound remains open."],
     ["LC","B3 receiver location, balanced","CR-REC-3","C-B3-X/Y","Ø0.062 candidate","radius tC/2",.031,.031+head,"mm radial centre offset","M05; handed A/B/C","One-at-a-time absolute radial ceiling at fixed tray radius 0.031, without retained headroom."],
     ["LT","B3 tray bore location, balanced","TR-BORE-3","T-B3-X/Y","Ø0.062 candidate","radius tT/2",.031,.031+head,"mm radial centre offset","M04; handed D/E/F","One-at-a-time absolute radial ceiling at fixed receiver radius 0.031, without retained headroom."]]
    write(out,"relative_location_budget","id|characteristic|features|primitives|input_envelope|support_operation|charged_radial_mm|single_term_ceiling_radial_mm|unit|inspection|dependency",rows)
    # Duplicate geometry identities stay explicit in source crosswalk. H enters both depth losses together.
    write(out,"derived_budget_limits","characteristic|basis|single_variable_screen|units|domain",[
     ["Cradle or tray independently", "Other member fixed at balanced radius 0.031",2*(.031+head),"mm diameter","Mathematical ceiling, no unallocated policy reserve."],
     ["Bore diameter","Other terms fixed; lower bore radius only",8.984-2*head,"mm minimum diameter","External extension beyond original DTE; independent screen only."],
     ["Shank diameter","Other terms fixed; inclined support multiplies radius",8+2*head/b["kmax"],"mm maximum diameter","Analytical screen; a new fastener still needs engineering validation."],
     ["Front pierced depth","Divide shared extra debit by both fixed upper slope norms",b["Hmax"]+head/((b["receiver_depth"]+b["bore_depth"])/b["Hmax"]),"mm maximum depth","Screen extends beyond accepted DTE; linked size, capture and structural checks are open."],
     ["Bore-slope norm at fixed H","Budget for independent −z pT contribution",(b["bore_depth"]+head)/b["Hmax"],"mm/mm","Transfer into actual process needs review; bound on the isolated term."],
     ["Projected receiver slope","Fixed H and unchanged projection/tilt-block envelopes",(b["receiver_depth"]+head)/b["Hmax"],"mm/mm","Recompute coupled tilt-block and shank ellipse before widening any primitive."],
     ["P1/P2 size, pitch, relief and seats","Shared feasible set; independent primitive maxima are not additive","Recompute uniform() on the proposed joint domain","","Envelope caps are listed in sealed SCHEDULE; no new independent allowances."],
     ["Shared setup C/T","Common X/Y cancels in this anchored intercept; tray setup also shifts h","±0.010 per axis in original DTE","mm","Never budget ±0.010 twice as local B3 mismatch."]])
    def svals(key):
        s=S.get(key,{})
        return [s.get("median_delta_mm"),s.get("mean_abs_delta_mm")]
    roots=[
     ("R01","Local receiver/bore X contrast","CR-REC-3; TR-BORE-3","C-B3-X; T-B3-X","D_X = C − T; opposing signs add","direct with pose interaction","A_X_MIDPOINT","GC-16/19","Signed receiver and bore intercepts in calibrated functional frames; paired serials."),
     ("R02","Local Y contrast","CR-REC-3; TR-BORE-3","C-B3-Y; T-B3-Y","D_Y = C − T; projection sign depends on limiting contact normal","direct","near Y neutralization","GC-16/19","Compare paired X and Y intercept covariance; check clock bias."),
     ("R03","Feature pair midpoint","CR-REC-3; TR-BORE-3","C/T-B3-X/Y","Common shift re-enters only through (F−I)m","coupled","exact transformation","GC-16/19","Measure in separate component frames and retain transformations."),
     ("R04","Bore size and inward form","TR-BORE-3","T-B3-D/F","Larger bore opens passage; inward lobe consumes directional radius","direct","B_BORE_SIZE_FORM","GC-18/20","Dense scan, section coverage and validated functional association."),
     ("R05","Bolt eccentricity","BL-THR-3","H-B3-X/Y","Fη changes shank centre relative to receiver","direct","C_SHANK_ECCENTRICITY","GC-16 + hardware specification","Paired thread/shank rotation and runout test."),
     ("R06","Receiver inclination X","CR-REC-3","C-B3-SX","+z s and ellipse projection","direct / seat coupled","D_RECEIVER_SX","GC-16/17","Calibrated threaded mandrel across heights/reinsertions."),
     ("R07","Receiver inclination Y","CR-REC-3","C-B3-SY","+z s and ellipse projection","direct / seat coupled","D_RECEIVER_SY","GC-16/17","Calibrated threaded mandrel across heights/reinsertions."),
     ("R08","Bore inclination X","TR-BORE-3","T-B3-SX","−z pT,x","direct","D_BORE_SX","GC-19","Section centres and registered end bands."),
     ("R09","Bore inclination Y","TR-BORE-3","T-B3-SY","−z pT,y","direct","D_BORE_SY","GC-19","Section centres and registered end bands."),
     ("R10","Pierced depth","TR-FLG-F","T-FLG-F","H multiplies relative slope; limiting end may switch","coupled","D_FLANGE","GC-21","Actual lip and top/bottom measured at B3."),
     ("R11","Six seat residuals","CR-SEAT-1..3; TR-PAD-1..3","C/T-S1..3-Z","Set heave/roll/pitch and can invalidate comparison poses","pose mediated","E_SEAT_HEIGHT","A/D targets","Actual footprints, force state, remount and three-contact closure."),
     ("R12","Guide pitch / yaw","CR-PIN-1/2; TR-ROUND; TR-SLOT-S","C/T-PITCH-X/Y; guide size/form/slope","P1 sets planar play, transverse P2 bounds yaw; −310 sin γ dominates Y","pose mediated","uniform guide bound","M12; WS03 locator controls","Measure guide boundaries and reproduce reachable yaw."),
     ("R13","Common setup","Cradle and tray guide/bolt patterns","C/T-SET-X/Y; C/T-SEAT-Z0","Horizontal intercept cancels at P1; tray coordinates and heave enter h","shared / correlated","exact anchored algebra","M12 + part process","Separate fixture/global shift from local residual; observe actual routing."),
     ("R14","Thread, mandrel and physical registration","CR-REC-3; A/B/C; D/E/F","outside accepted vector","Bias can rotate or translate reported relative axes","measurement / transfer","unmeasured","M05/M12","Thread definition, working length, calibration, transfer stability and uncertainty."),
    ]
    write(out,"root_cause_matrix","id|contributor|feature|primitive|signed_mechanism|path|evidence|median_panel_delta_mm|mean_abs_panel_delta_mm|proposed_control|evidence_status|required_physical_evidence",
      [[*r[:7],*svals(r[6]),r[7],"Synthetic geometric evidence only" if i<13 else "Unmeasured physical mechanism",r[8]] for i,r in enumerate(roots)])
    register_plans(out,ws)
    stat={r["scenario"]:r for r in model.read(out/"statistical_comparison.csv")}
    alt=[]
    for o in opts:
        name=o["option"];st=stat[name]
        for feature,primitive,frm,key,control in [
            ("CR-REC-3","C-B3-X/Y","A | B | C","receiver_zone_diam_mm","B3 threaded pitch-axis intercept; direction retained"),
            ("TR-BORE-3","T-B3-X/Y","D | E | F","tray_zone_diam_mm","B3 clearance axis intercept; full depth retained"),
            ("Receiver–bore pair","C/T-B3-X/Y","M12 common registration","location_consumption_mm","Relative signed vector and transport")]:
            diam=key!="location_consumption_mm";legacy=(name=="D" or (name=="C" and feature=="CR-REC-3")) and diam
            zone="Equivalent circumscribed diameter for existing ±0.135 X/±0.006 Y rectangle" if legacy else "Independent design-study cylindrical diameter" if diam else "Pair radial consumption; D adds common transport"
            sd=st["sd_C_mm" if feature=="CR-REC-3" else "sd_T_mm" if feature=="TR-BORE-3" else "sd_DX_mm"]
            alt.append([name,feature,primitive,control,frm,"Project (160,0); local (310,55) mm",key,o[key],zone,o[key]/2 if diam else o[key],
              sd,o["uniform_lower_mm"],float(st["minimum_L_mm"]),"X dominant in archived midpoint diagnostic; signed effectiveness depends on direction",
              "M04/M05/M12 and transfer ≤0.007 mm pair; D requires pairing policy","Decline C: strict reachable failure" if name=="C" else "Proposed for design-authority evaluation",RELEASE])
    write(out,"tolerance_allocation_options","option|feature|primitive|characteristic|datum|basic_geometry|variable|value_mm|interpretation|worst_radial_term_mm|conditional_signed_X_SD_mm|all_domain_lower_mm|fixed_population_min_L_mm|sensitivity|evidence_required|decision|release",alt)
    write(out,"tracker","workstream|scope|delivery|verification|scope_note",[
     *[[f"WS-{i:02}",n,"COMPLETED","VERIFIED",note] for i,(n,note) in enumerate([
     ("Problem definition","Centred nominal Python check accepted."),("Dimensional architecture","Feature/interface/contributor architecture reviewed."),("Functional GD&T and datums","WS-03 numerical and logical verifier replayed."),("One-dimensional stacks","Inherited accepted baseline."),("Coupled worst case","DTE-01 closed synthetic model."),("Statistical model","Issued STS-01 input model."),("Monte Carlo","19 groups and 110,000 predecessor trials replayed."),("B3 clearance refinement","22 groups; 10,000 original identities reconciled."),("B3 root cause and tolerance allocation","Analytical design study and independent 21-group verification; drawing and physical validation open.")],1)],
     *[[f"WS-{i:02}",n,"NOT STARTED","NOT STARTED",note] for i,n,note in [(10,"Process capability","Requires measured process and measurement-system evidence."),(11,"CAD assembly","Released design authority and geometry required."),(12,"Gap and flush","Retain four stations and accepted limits."),(13,"Design improvement","Proposal comparison and release are separate decisions."),(14,"Final project report","Consolidation after remaining workstreams.")]]])
    # Synthetic per-source magnitudes below describe signed decomposition at archived
    # registered reference poses. Nonlinear guide and physical-transfer terms have no
    # independent random scalar in STS-01, so retain their explicit unestimated status.
    decomp=list(model.read(out/"B3_contributor_decomposition.csv"))
    arrays={key:np.array([float(v[key]) for v in decomp]) for key in
      ("yaw_x","yaw_y","pose_translation_x","pose_translation_y","hardware_x","hardware_y","height_receiver_slope_x","height_receiver_slope_y",
       "receiver_depth_x","receiver_depth_y","bore_depth_x","bore_depth_y","seat_depth_x","seat_depth_y","bore_d_mm","form_mm","tilt") if key!="tilt"}
    norm=lambda a,bb:np.hypot(a,bb)
    magnitude={"G":norm(arrays["yaw_x"]+arrays["pose_translation_x"],arrays["yaw_y"]+arrays["pose_translation_y"]),
       "HX":norm(arrays["height_receiver_slope_x"],arrays["height_receiver_slope_y"]),"E":norm(arrays["hardware_x"],arrays["hardware_y"]),
       "AR":norm(arrays["receiver_depth_x"]+arrays["seat_depth_x"],arrays["receiver_depth_y"]+arrays["seat_depth_y"]),
       "AT":norm(arrays["bore_depth_x"],arrays["bore_depth_y"]),"B":(9-arrays["bore_d_mm"])/2,
       "F":np.abs(arrays["form_mm"])}
    multi=[]
    for opt in opts:
        lab=opt["option"]
        for row in rows[:-2]:
            code=row[0];x=magnitude.get(code); basis=(
              "Archived selected-pose proxy. The guide proxy combines yaw and reference translation and does not reproduce the all-pose maximum." if code=="G" else
              "Signed reference diameter loss/2 across 10,000 original pairs." if code=="B" else
              "Fixed 10,000 selected-pose magnitude or radial form amplitude. These inputs are shared across the five alternatives." if x is not None else
              "Coupled enclosure or unqualified physical allowance; no independently identified STS scalar.")
            multi.append([lab,row[2],row[3],row[1],row[4],row[5],row[6],float(np.mean(x)) if x is not None else None,
                float(np.quantile(x,.95)) if x is not None else None,basis,opt["uniform_lower_mm"],row[9],row[10],RELEASE])
    write(out,"allocation_feature_detail","option|feature|primitive|controlled_characteristic|nominal_or_model_envelope|radial_interpretation|worst_radial_mm|conditional_mean_mm|conditional_p95_mm|statistic_and_scope|all_domain_lower_mm|verification|authority_evidence|release_status",multi)
    pcov=list(model.read(args.ws08/"accepted/baseline/issued/Primitive_covariance.csv"));pm={q["ID"]:q for q in pcov}
    vc,vt,cov=(float(pm["C-B3-X"]["C-B3-X"]),float(pm["T-B3-X"]["T-B3-X"]),float(pm["C-B3-X"]["T-B3-X"]))
    write(out,"synthetic_dependence_basis","source|receiver_var_mm2|tray_var_mm2|covariance_mm2|contrast_SD_mm|meaning",[
        ["Issued WS-06 STS-01 covariance",vc,vt,cov,math.sqrt(vc+vt-2*cov),"Cradle and tray B3-X share no cross-component latent factor in the issued covariance. Within-component pattern factors remain present."],
        ["Original fixed 10,000",float(stat["Original"]["sd_C_mm"])**2,float(stat["Original"]["sd_T_mm"])**2,float(stat["Original"]["cov_CT_mm2"]),float(stat["Original"]["sd_DX_mm"]),"Finite realized sample covariance differs from population expectation. It is not evidence of physical process correlation."]])
    ws.close()
def register_plans(out,ws):
    srcdat=extract(ws,"Datum frames","Datum")
    write(out,"datum_review","datum|component|precedence|features|functional_datum|new_DOF|simulator|mobility|ideal_rank|freedoms_remaining",
          [r[:8]+[rank,free] for r,rank,free in zip(srcdat,[3,5,6,3,5,6],["Tx, Ty, Rz","Rz","None ideally","Tx, Ty, Rz","Rz","None ideally"])])
    gr=[
    ("GC-16","CR-REC-1..3","Pitch-cylinder axes of the installed threaded pattern","A | B | C","Position at RFS; retain basic pattern, consider local B3 tightening only with clear scope. RMB datum realization where eligible.","Position of extracted functional axes with explicit datum system and pattern combination per ISO 5458; specify thread axis extraction.","M05/M12","Actual mandrel-axis transfer; diameter is twice radial allowance. Existing orientation through engaged thread must be established."),
    ("GC-17","CR-REC-3","Projected guided axis","A | B | C","Projected position only as an alternative for the applicable receiver-axis limit; define projection plane, direction and extent.","Assess projected zone indication in the selected ISO 1101 edition; define projection extent and associated thread axis.","M05/M12","Stand-off, receiver engagement, projected length and assembly sequence unknown. Avoid duplicate projected tilt debit."),
    ("GC-18","TR-BORE-1..3","Finished through-bore size","None","Determine local size and applicable size-envelope rule for actual feature class; approve size limits.","Specify size operator under ISO 14405-1; envelope requirement needs explicit invocation where intended.","M04","Ø9.00 nominal. DTE ±0.016 is a study envelope. Actual qualified usable opening must be measured."),
    ("GC-19","TR-BORE-1..3","Bore-axis position and orientation","D | E | F","Pattern at RFS with basic coordinates and correct simultaneous/separate requirement context; avoid granting bonus in the study.","Define the derived features, independent/combined pattern and tolerance-zone association under ISO 1101/5458.","M04/M12","Separate B3 subset only if three-hole pattern and assembly evidence support it. Keep finite-depth bore shape visible."),
    ("GC-20","TR-BORE-3","Local inward wall restriction","None","Conditional cylindricity when bore size and position do not bound harmful local form; define extent.","Select a form specification and association covering the usable axial interval. Define extraction, filtering and scope.","M04","Add a drawing form control only after proving additional functional coverage; check form independently of feature location."),
    ("GC-21","TR-FLG-F","Pierced depth at B3","None","Specify local pierced thickness and extent; establish actual entry/exit planes.","Specify intended distance/size operator and evaluation region across the front flange.","M04","8 mm nominal. Chamfers and edge breaks affect the slender passage and physical sampling."),
    ("GC-22","TR-CLAMP-3","Head/washer support land","D if invoked","Parallelism conditional on approved bearing geometry and existing land controls.","Conditional orientation specification to the tray primary when an approved bearing area justifies it.","M11/M04","Clamp load, footprint and tightening order require proof that the three seats stay engaged."),
    ("F2-B3","Actual assembled pair","Minimum shank reserve over depth and reachable poses","A/B/C and D/E/F registered","Functional assembly verification plan supplement; no component pattern is its own datum.","Separate functional acceptance plan supplement with agreed verification operator and decision rule.","M04/M05/M12","Continuous all-pose bound or an actual violating pose. A gauge at one seated pose cannot prove the universal minimum.")]
    write(out,"GDT_control_proposals","track|proposal|feature|measurand|datum_sequence|provisional_specification|inspection|evidence_gate|release",
          [[track,*r[:4],r[4 if track=="ASME" else 5],r[6],r[7],RELEASE] for track in ("ASME","ISO GPS") for r in gr])
    met=[
    ("M12-A/D","Support targets","CR-SEAT-1..3 / TR-PAD-1..3","Approved finite support footprints at three noncollinear stations","Cradle and tray separately; primary first","Use three calibrated coplanar pads on intact bearing areas outside the coincident bolt bores. Record contact map and approved preload/temperature.","Primary contact plane and retained three contact coordinates, deflection and repeatability; lock Tz, Rx, Ry","Repeated seating; inspect transfer witnesses; test free-state versus clamped lift.","Target extents, loads, gravity orientation and physical validation OPEN."),
    ("M12-B/E","Planar origin","CR-PIN-1 / TR-ROUND","P1 straight working barrel/receiving bore","Maintain A or D; establish B or E second","Contracting equivalent simulator on installed pin or expanding equivalent on bore, axis constrained normal to primary; exclude lead-ins; survey centre and effective engagement.","Constrained associated axis and planar origin under agreed boundary. Retain full transform and any permitted shift.","Repeat sleeve/mandrel setting, rotate master, compare electronic and hard-simulator results.","No adjustable best fit of bolt holes; datum-shift entitlement requires approved specification."),
    ("M12-C/F","Clock and registration","CR-PIN-2 / TR-SLOT-S","Transverse P2 or opposed straight slot sides","Maintain A,B or D,E; establish C or F last","Relieved carriage jaws contact only transverse working features. Slot ends and longitudinal travel remain clear. Survey calibrated witnesses common to both independent fixtures.","Constrained yaw and full proper 4×4 rigid transform, uncertainty/covariance, residuals, handedness; register nominal origins.","Repeat remounts, reverse approach, validate with calibrated master and an unused witness. Budget 0.007 mm is a design condition, not observed fixture performance.","Approve simulator contact geometry, contact height, admissible mobility, SR/S01–S04."),
    ("M05-R","Receiver pitch-cylinder axis","CR-REC-3","Functional thread-guided intercept and direction at nominated working plane","Hold A/B/C throughout","Use calibrated pitch-compatible threaded mandrel. Define allowable fit from released thread class, effective engagement, load direction and insertion torque; currently TBD. Record seating depth and orientation. Scan at ≥3 separated shank heights; repeat at 0°/180° orientation where interface permits.","Fit cylindrical target bands to a line with stated weights and validate against bolt-guiding function; report XY intercept, slope and covariance over H, including pitch-to-mandrel disagreement.","Reinsert, reverse calibrated artefact/runout where physically possible; check two mandrels against master and actual fastener. Preserve raw planes, points, torque and mandrel ID.","Do not use free least-squares thread axis as a substitute for validated guidance."),
    ("M05-H","Bolt-guidance envelope","BL-THR-3","Actual shank OD/runout/eccentricity relative to thread","Matched to qualified receiver reference","Survey fastener across working length and orientations in reference thread master. Record total indication, eccentricity vector and maximum external support by depth.","Bound actual inclined support radius rather than automatically equating total runout with radial eccentricity.","Inspect across approved fastener/receiver fit, load and engagement extremes.","Thread spec, seating state, fastener tolerances and free angular play OPEN."),
    ("M04-H","Front pierced depth","TR-FLG-F","Local lower and upper material boundaries along bore","Maintain D/E/F","Scan both end lands around B3; identify actual lips, edge breaks, taper and local axial positions. Record z=0, z=H and measured usable depth.","Local axial span and two registered boundary traces; separate chamfer from full working bore.","Calibrated thickness artefact; repeat probe approach/flip using witness transform.","No nominal H substitution for a real part."),
    ("M04-B","Bore axis, size and form","TR-BORE-3","Entry, middle, exit geometry including inward extrema","Maintain D/E/F; functional frame fixed","Start with five section bands at z/H = 0, .25, .5, .75, 1, moved just inside measured working lips with shift logged. Initially acquire 128 angles/rev, repeat at 256 and add staggered helical or axial coverage. Preserve unfiltered raw points and stylus metadata.","Report individual sections, diameters, centres, axis, signed cross-sectional support and inward lobes. Choose diameter/axis/form association required by governing drawing; compare functional clearance using actual profiles.","Set angular spacing ≤ λθ,min/4 in circumferential arc and axial spacing ≤ λz,min/4 for features of concern; establish wavelengths via dense comparison. Qualify filter, stylus and edge access against calibrated lobed artefact.","Finite scans alone do not bound unsampled defects. Point-cloud support fits assume convex sections; for arbitrary inward dents use a material/inscribed clearance test with interpolation error bound."),
    ("M11","Clamp-disturbance check","TR-CLAMP-3 / CR-SEAT-3","Seated pose change on tightening","Measure pre/post in fixed project frame","Apply actual tightening sequence and specified load after authority defines them. Check support engagement and clearance with bolt/washer stack installed.","Record change in contact, heave/roll/pitch and B3 reserve across repeats.","Verify fixture does not carry a fourth seating load; investigate lift-off or distortion.","Conditional GC-22 and rigid-body model applicability."),
    ("M04/05/12-F","Functional decision","B3 pair","Minimum radial reserve over all reachable poses and actual pierced depth","Map both part frames into one project frame","Use calibrated clouds/mandrel/fastener and qualified fixture transforms with feasible P1/P2 contact. Evaluate lower all-pose bound and strict reachable upper witness; keep witness IDs and raw data.","Proposed guard: accept if Lmeas − Umeasurement ≥ 0.20; reject if actual-pose upper + Umeasurement < 0.20; otherwise indeterminate.","Compare blinded results with calibrated boundary artefact and functional gauge. One passing probe motion demonstrates only that pose; retained role depends on coverage.","Contract decision rule, coverage probability and uncertainty budget await sign-off.")]
    write(out,"CMM_verification_plan","method|characteristic|feature|working_extent|registration|acquisition|association_and_output|qualification|open_conditions",met)
    un=[
    ("U01","CMM volumetric scale, squareness and drift","Calibrated length standards in task volume and orientation","Calibration Type B + drift repeats","Common scale and geometric correlation across XY/fixtures"),
    ("U02","Probe/stylus calibration, bending and direction","Probe master at actual styli/orientations and speeds","Type A repeats + certificate Type B","Direction dependent; common scanning bias"),
    ("U03","Mandrel pitch fit, seating torque and engagement","Reinsert two characterized mandrels in reference and production threads","Crossed Type A + master certificate","Common mode intercept/tilt across heights"),
    ("U04","Mandrel runout, straightness, concentricity","Ring/band calibration and reversal of mandrel/master","Type A/B source and reversal model","Fit intercept and slope jointly across heights"),
    ("U05","Target geometry, fixture deformation, re-fixturing","Repeat seating at independently surveyed supports/loads","Repeat experiments and support calibration","All points share the realized plane"),
    ("U06","P1/P2 simulator contacts and frame transfer","Repeat whole datum sequence and survey independent witness artefacts","Type A repeats + separate bias study","Common clock/translation couples all features and both measured axes"),
    ("U07","Temperature gradients and expansion","Record part, fixture and CMM temperatures; verify material coefficients","Sensors Type B; drift repeats; coefficients pending","Correlated drift by session and material"),
    ("U08","Unobserved lobes, sampling and probe access","Density doubling/helical scan, calibrated lobed/master section, edge tests","Resolution bias envelope or validated residual model","Angular/axial neighbours and edge bands correlated"),
    ("U09","Association/filter, end-plane and axial depth","Re-evaluate raw points under approved operator; compare qualified algorithm/artefact","Validated algorithm and association bias; bound switches","Minimum section or support direction may switch"),
    ("U10","Operator, setup, re-fixturing, repeatability","Crossed and nested MSA with randomized order","Variance components with confidence intervals","Avoid counting fixture/mandrel repeats twice"),
    ("U11","Receiver–fastener proxy and actual service geometry","Cross-check physical bolt envelope in representative thread fit","Paired bias and equivalence study","Fit may couple seating, tilt, eccentricity"),
    ("U12","Numerical enclosure and physical model discrepancy","Record solver bracket independently; qualify geometric model with boundary masters","Numerical bracket known per trial; physical discrepancy unmeasured","Keep solver L/U separate from measurement uncertainty and model-form uncertainty")]
    write(out,"measurement_uncertainty_budget","id|source|evidence_method|evaluation|covariance_or_dependency|numerical_standard_uncertainty|evidence_status",
          [[*r,None,"Unmeasured for the physical task" if r[0]!="U12" else "Numerical brackets known; physical discrepancy unmeasured"] for r in un])
    msa=[
    ("MS1","Calibration and traceability","CMM, masters, tactile system, mandrels and two simulator fixtures","Record serials, lab certificates, uncertainty, expiry, ambient and compensation. Use calibrated check standards before/after each session.","Traceability chain, bias and drift by session; investigate out-of-control checks before use."),
    ("MS2","Crossed repeatability and reproducibility","Proposed 10 representative paired assemblies × 3 operators × 2 setups × 3 independent remounts; 180 paired readings","Randomize blind order within feasible blocks. Sample near and away from the service boundary. Include extremes of usable thread and bore form.","Mixed model with serial, operator, setup, interactions and repeat variance; show uncertainty on components and near-limit agreement."),
    ("MS3","Mandrel insertion/removal","On a stratified subset and reference thread, cross two qualified mandrels and at least three reinsertions per condition","Hold datum fixture for within-mandrel repeats; alternate orientation and record torque, engagement and extracted slope.","Separate mandrel/receiver, reinsert and orientation effects; quantify extrapolated intercept and tilt covariance."),
    ("MS4","Frame transfer stability","Re-fixture parts independently, include both fixtures and at least two sessions","Survey common artefact and hold-out witnesses. Retain transformations; compare signed X/Y, yaw and translations in project coordinates.","Report transfer residuals at B3, drift and uncertainty, test the ≤0.007 mm physical transfer requirement independently."),
    ("MS5","Gauge-to-CMM functional agreement","Blinded calibrated boundary artefacts and paired parts spanning positive/negative margin","Evaluate same service definition, loads, working depth and pose coverage; log indeterminate outcomes.","Paired bias and interval-of-agreement with uncertainty; review false accepts/rejects around 0.20 mm."),
    ("MS6","Uncertainty and release decision","Combine task-specific calibration results and MSA; avoid duplicate components","Away from switching, use u²=JΣJᵀ. For minima, switches or bounded biases propagate full covariance and profile envelopes through geometry. Validate coverage; select k by agreed risk.","Obtain signed decision rule, traceable U for the measurand, threshold risk agreement and qualification review. No physical qualification result exists.")]
    write(out,"MSA_plan","id|purpose|proposed_design|execution|evaluation_and_gate",msa)
    processes=[
    ("P1","Independent machining","Local receiver/bore and each pattern pitch","Fixture origins may differ; machine-coordinate coincidence gives no pair guarantee","Reference each component to its functional frame and track setups","Serial-linked signed intercept/slope distributions, tool wear and datum studies","M04/M05/M12 on both; demonstrate interchangeability and stability"),
    ("P2","Separately qualified functional frames","Suppress nonfunctional fixture-to-part transformation","Each frame can retain a different clock or locator contact bias","Fixtures physically realize A/B/C and D/E/F in order","Calibrated frame witnesses, repeat seating and between-fixture transfer","Independent qualification, phase checks; pair validation at B3"),
    ("P3","Common setup or coordinate transfer","May reduce differential registration; common shift also possible","Shared setting can hide a bias when components are separately remounted","Maintain each functional frame, including P2 relief, and check independent masters","Paired before/after covariance, drift and out-of-fixture measurements","Higher registration burden; demonstrate service replacement interchangeability"),
    ("P4","In-process probing and corrective machining","Targets individual intercepts, pattern pitch or axis direction before completion","Probe bias may be repeated by the machining and checking loops","Use calibrated functional frame; separate final inspection chain","Independent before/after and final CMM comparisons, correction limits and tool history","Verify untouched features, geometry after joining/clamping and independent acceptance"),
    ("P5","Dedicated functional checking fixture","Screens a physical boundary under defined support and guidance","Single centre pose preferentially hides adverse installation extremes","Calibrated guide freedom and full thickness/hardware proxy; trace seat loads","Boundary artefacts, coverage study over pose, gauge uncertainty and stability","Correlate to CMM; finite gauging needs separate universal certificate"),
    ("P6","Selective matching/controlled pairing","Directly restricts relative vector while individual offsets may remain large","Imposed correlation may disappear on service replacement","Serialize both members; preserve individual functional datum registration","Paired process observations, transfer records, pairing logistics, replacement protocol","High traceability burden; blind change-part challenge and oversight of unpaired spares")]
    write(out,"manufacturing_strategy_comparison","id|strategy|geometric_target|common_or_differential_risk|datum_preservation|process_evidence|verification_burden",processes)
    decisions=[
      ("DA01","Balanced A is the interchangeable starting candidate","Approve or decline Ø0.062 cradle and tray intercept-zone candidates, conditional on every other budget term.","Design and manufacturing","OPEN"),
      ("DA02","B and C2 are feasible asymmetric study alternatives","Select by independent process evidence and service interchangeability, retaining whole pattern scope.","Design and manufacturing","OPEN"),
      ("DA03","Reject C as a universal DTE allocation","Strict reachable counterexample at 0.185126 mm; original receiver allowance plus proposed tray tightening is insufficient.","Dimensional engineering","Technical finding verified; drawing decision OPEN"),
      ("DA04","D requires explicit matching and replacement controls","Approve a ≤0.063 mm paired radial contrast condition, per-part extents and transfer qualification. Repair/replacement must meet same pair condition.","Design, service and quality","OPEN"),
      ("DA05","Establish standard and document authority","Get signed PO, quality agreement, released drawing/PMI, referenced editions, amendments, units, general tolerances and precedence. Resolve WS03 S01–S06.","Design authority and customer","OPEN"),
      ("DA06","Qualify datum model and 0.007 mm bridge","Release finite pads, P1/P2 working intervals, simulators, permitted shift, stability and quantified mapping to model inputs. Study allowance is not an uncertainty estimate.","Metrology and design","OPEN"),
      ("DA07","Confirm actual thread and shank guidance","Establish class, engagement, mandrel equivalence, stand-off and worst bolt eccentricity/angle over actual working thickness.","Fastener design and metrology","OPEN"),
      ("DA08","Retain Ø9 mm nominal bore for current study","Enlargement requires flange ligament, edge distance, washer/head footprint, contact pressure, preload/load path, fatigue, corrosion and manufacturing assessment.","Structural and product design","OPEN for separate change"),
      ("DA09","Approve measurement method and risk rule","Obtain task-specific covariance, physical validation, three-state decision, acceptable risk and MSA results before product acceptance.","Quality authority","OPEN"),
      ("DA10","Preserve original 110 open cases","Proposals are synthetic redesign cases. Obtain additional continuous bounds or strictly reachable violating poses on unchanged physical vectors for any baseline reclassification.","Dimensional engineering","Baseline retained")]
    write(out,"design_authority_decisions","id|finding|action_or_required_evidence|owner_role|status",decisions)
    std=[("ASME","ASME Y14.5-2018 (R2024)","Functional datums, threads, position, basic dimensions, projected zones","https://webstore.ansi.org/standards/asme/asmey142018r2024","Reaffirmation shown; ANSI lists no amendments/corrections. Confirm committee errata and controlled licensed copy before release."),
    ("ASME","ASME Y14 committee / publications information","Authoritative errata workflow and project-level edition lock","https://cstools.asme.org/csconnect/CommitteePages.cfm?Committee=C64000000&CommitteeErrata=yes","Public Y14 list of approved errata yet to be published showed no records on 2026-12-05. Confirm the controlled contract copy and any already incorporated corrections."),
    ("ASME","ASME Y14.41-2026","Digital product definition and MBD","https://www.asme.org/codes-standards/find-codes-standards/y14-41-digital-product-definition-data-practices","Published candidate. Contract has not invoked it."),
    ("ISO GPS","ISO 8015:2011","Fundamental specification rules and independency","https://www.iso.org/standard/55979.html","Published catalogue record."),
    ("ISO GPS","ISO 1101:2017","Geometrical specifications, form/location/orientation","https://www.iso.org/standard/66777.html","Published catalogue record."),
    ("ISO GPS","ISO 5459:2024","Datum systems and association","https://www.iso.org/standard/87855.html","Edition 3 catalogue record."),
    ("ISO GPS","ISO 5458:2018","Patterns and combined geometrical specifications","https://www.iso.org/standard/65559.html","Published catalogue record."),
    ("ISO GPS","ISO 2692:2021","Material requirements and reciprocity if invoked","https://www.iso.org/standard/74592.html","Published catalogue record."),
    ("ISO GPS","ISO 14405-1:2025","Linear size operators","https://www.iso.org/standard/14405-1","Published catalogue record."),
    ("ISO GPS","ISO 16792:2021","Digital product definition data","https://www.iso.org/standard/73871.html","Published catalogue record; check applicable successors or corrections at project lock."),
    ("ISO GPS","ISO 14253-1:2017","Decision rules for conformity / nonconformity","https://www.iso.org/standard/70137.html","Candidate only; obtain contractual decision rule."),
    ("Metrology","ISO 15530-3:2011","Task-specific uncertainty with calibrated workpieces","https://www.iso.org/standard/53627.html","Catalogue confirms calibrated workpiece approach."),
    ("Metrology","ISO 10360-2:2009","CMM performance testing for linear dimensions","https://www.iso.org/standard/40954.html","Machine performance informs the task-specific uncertainty budget."),
    ("Metrology","JCGM 100:2008 and 106:2012","Uncertainty and conformity decision principles","https://www.bipm.org/en/committees/jc/jcgm/publications","Guides; application and risk levels require approval.")]
    write(out,"standards_catalogue","track|reference|application|source_URL|catalogue_observation|review_date|contract_status",
          [[*r,"2026-12-05","Unresolved; check controlled edition, corrections and contractual order at release"] for r in std])

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ws08",type=Path,required=True);parser.add_argument("--ws03",type=Path,required=True);parser.add_argument("--out",type=Path,required=True)
    build(parser.parse_args())
