"""AP242/XDE exchange. Only the generated timestamp in the STEP header is normalized."""
import re
from pathlib import Path
import cadquery as cq
from cadquery.occ_impl.assembly import toCAF
from OCP.IFSelect import IFSelect_RetDone
from OCP.Interface import Interface_Static
from OCP.STEPControl import STEPControl_Controller, STEPControl_AsIs
from OCP.STEPCAFControl import STEPCAFControl_Writer, STEPCAFControl_Reader
from OCP.TDocStd import TDocStd_Document
from OCP.TCollection import TCollection_ExtendedString
from OCP.TDataStd import TDataStd_Name
from OCP.TDF import TDF_Label, TDF_LabelSequence
from OCP.XCAFApp import XCAFApp_Application
from OCP.XCAFDoc import XCAFDoc_DocumentTool
from OCP.TopLoc import TopLoc_Location

ASSEMBLY_FILE="WS11_EV_Battery_Mounting_Assembly.step"
def document():
    doc=TDocStd_Document(TCollection_ExtendedString("BinXCAF"))
    XCAFApp_Application.GetApplication_s().InitDocument(doc)
    return doc

def write(path,name,obj):
    STEPControl_Controller.Init_s()
    if not Interface_Static.SetCVal_s("write.step.schema","AP242DIS"):raise RuntimeError("AP242 unavailable")
    if not Interface_Static.SetCVal_s("write.step.unit","MM"):raise RuntimeError("STEP unit")
    if isinstance(obj,cq.Assembly):
        _,doc=toCAF(obj,True)
    else:
        doc=document()
        st=XCAFDoc_DocumentTool.ShapeTool_s(doc.Main())
        label=st.AddShape(obj.wrapped,False)
        TDataStd_Name.Set_s(label,TCollection_ExtendedString(name))
    writer=STEPCAFControl_Writer();writer.SetNameMode(True);writer.SetColorMode(False)
    if not writer.Transfer(doc,STEPControl_AsIs) or writer.Write(str(path))!=IFSelect_RetDone:
        raise OSError(f"STEP export failed for {path}")
    raw=Path(path).read_bytes()
    fixed,count=re.subn(rb"(FILE_NAME\('[^']*',')\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(')",rb"\g<1>2026-12-11T00:00:00\2",raw,count=1)
    if count!=1:raise ValueError("Unexpected STEP header layout")
    Path(path).write_bytes(fixed)

def read(path):
    raw=Path(path).read_text(encoding="ascii")
    if "AP242_MANAGED_MODEL_BASED_3D_ENGINEERING" not in raw.split("ENDSEC;",1)[0] or "SI_UNIT(.MILLI.,.METRE.)" not in raw:
        raise ValueError(f"STEP protocol or length unit mismatch: {path}")
    reader=STEPCAFControl_Reader();reader.SetNameMode(True)
    if reader.ReadFile(str(path))!=IFSelect_RetDone:raise OSError(f"Cannot read {path}")
    doc=document()
    if not reader.Transfer(doc):raise OSError("XDE transfer failed")
    tool=XCAFDoc_DocumentTool.ShapeTool_s(doc.Main())
    roots=TDF_LabelSequence();tool.GetFreeShapes(roots)
    if roots.Length()!=1:raise ValueError("Expected one independent root")
    nodes,parts={},{}
    def visit(label,parent,loc,world_parent):
        attr=TDataStd_Name()
        if not label.FindAttribute(TDataStd_Name.GetID_s(),attr):raise ValueError("Unnamed STEP definition")
        name=attr.Get().ToExtString()
        if name in nodes:raise ValueError(f"Duplicate definition {name}")
        world=world_parent.Multiplied(loc)
        def matrix(position):
            tr=position.Transformation()
            return [[tr.Value(i,j) for j in range(1,5)] for i in range(1,4)]
        nodes[name]=(parent,matrix(loc),matrix(world))
        children=TDF_LabelSequence();tool.GetComponents_s(label,children,False)
        if not children.Length():
            shp=cq.Shape.cast(tool.GetShape_s(label)).moved(cq.Location(world))
            if len(shp.Solids())!=1:raise ValueError(f"{name} is not a single solid")
            parts[name]=shp.Solids()[0]
        for i in range(1,children.Length()+1):
            ref=children.Value(i);target=TDF_Label()
            if not tool.GetReferredShape_s(ref,target):raise ValueError("Unresolved STEP reference")
            visit(target,name,tool.GetLocation_s(ref),world)
    visit(roots.Value(1),"",TopLoc_Location(),TopLoc_Location())
    return nodes,parts
