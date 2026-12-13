# CAD reference configurations

[Round](assemblies/Round/WS13_Round_Assembly.step) serves A, B, C2 and D. [E](assemblies/E/WS13_E_Assembly.step) changes only the B3 tray opening. The [issued predecessor](neutral-exports/WS11_EV_Battery_Mounting_Assembly.step) retains its own identity. Use the assembly roots for placed geometry and [STL files](stl/) for viewing.

Both configuration JSON files give local-to-G translations. The nine common components are byte-identical and stored once under [E components](components/E/). Substitute [the round tray](components/Round/T-TR.step) to reconstruct the other configuration. T-TR is based at P1 (−150, −55, 0) in G. Its local B3 centre (310, 55, 0) maps to (160, 0, 0). E has cap centres at X = 159.73 and 160.27 mm.

Each model has ten solid occurrences, 45 unordered pairs and eleven nominal contacts. The bolt-free CAD sweep checks a 16 mm vertical approach against six obstacles. The analytical path has different approach and obstruction assumptions. The smooth receiver cylinders, bolt heads, beam sections and contact lands include provisional geometry. See [parameters](cad-documentation/parameters.json), [reimport checks](cad-documentation/checks.json) and the [NX procedure](cad-documentation/WS13_NX_Manual_Verification.md). Its commands refer to the extracted WS-13 package. [Blank operator template](../data/templates/operator_template.csv)

The [offline viewer](../visualizations/interactive/assembly.html) uses an orthographic depth buffer. Click a part for its ID, toggle visibility, or isolate the B3 profile. Pan with Shift and drag or Shift and arrow keys. Reset restores the assembly view. All dimensions are model references. Use the neutral solids for engineering interrogation.
