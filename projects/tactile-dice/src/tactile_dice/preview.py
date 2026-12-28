"""Track recessed faces via boolean history for display only."""

import cadquery as cq
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
from OCP.TopTools import TopTools_ListOfShape


class MarkFaces:
    def __init__(self):
        self.marked = []
        self.body = None

    def cut(self, body, tool):
        operation = BRepAlgoAPI_Cut()
        arguments, tools = TopTools_ListOfShape(), TopTools_ListOfShape()
        arguments.Append(body.wrapped)
        tools.Append(tool.wrapped)
        operation.SetArguments(arguments)
        operation.SetTools(tools)
        operation.SetRunParallel(True)
        operation.Build()
        if not operation.IsDone():
            raise ValueError("Could not cut die marking")
        result = cq.Shape.cast(operation.Shape())
        sources = [*self.marked, *tool.Faces()]
        derived = []
        for source in sources:
            derived.append(source.wrapped)
            derived.extend(operation.Modified(source.wrapped))
            derived.extend(operation.Generated(source.wrapped))
        self.marked = [face for face in result.Faces()
                       if any(face.wrapped.IsSame(candidate) for candidate in derived)]
        self.body = result
        return result

    def groups(self, scale):
        """Partition the finished boundary without overlapping surfaces."""
        marked = self.marked
        plain = [face for face in self.body.Faces()
                 if not any(face.wrapped.IsSame(other.wrapped) for other in marked)]
        return tuple(
            (name, cq.Compound.makeCompound(faces).scale(scale) if scale != 1
             else cq.Compound.makeCompound(faces), color)
            for name, faces, color in (
                ("Body", plain, "#E8E1D3"), ("Markings", marked, "#397B80"))
            if faces
        )
