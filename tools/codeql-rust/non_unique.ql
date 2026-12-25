/** Trace the AST nodes and conflicting types behind the diagnostic count. */
import rust
import codeql.rust.internal.typeinference.TypeInference as TI
import codeql.rust.internal.typeinference.TypeInferenceConsistency as C

from AstNode n, TI::TypePath p, Location l
where C::nonUniqueCertainType(n, p) and l = n.getLocation()
select l.getFile().getRelativePath(), l.getStartLine(), l.getStartColumn(), l.getEndLine(),
  l.getEndColumn(), n.getPrimaryQlClasses(), n.toString(), TI::TypePath::printTypePathVerbose(p),
  TI::inferTypeCertain(n, p).toString()
