// Loads an ontology with the OWL API, resolves its single import to a local
// file (as Protégé does through catalog-v001.xml), checks the OWL 2 DL profile
// and asks HermiT for consistency. Run by scripts/validate.py:
//   java -cp <owlready2 HermiT jars> CheckImports.java ontology.owl importIRI local.owl
import java.io.File;
import org.semanticweb.HermiT.Configuration;
import org.semanticweb.HermiT.Reasoner;
import org.semanticweb.owlapi.apibinding.OWLManager;
import org.semanticweb.owlapi.model.AxiomType;
import org.semanticweb.owlapi.model.IRI;
import org.semanticweb.owlapi.model.OWLOntology;
import org.semanticweb.owlapi.model.OWLOntologyManager;
import org.semanticweb.owlapi.profiles.OWL2DLProfile;
import org.semanticweb.owlapi.profiles.OWLProfileViolation;
import org.semanticweb.owlapi.util.SimpleIRIMapper;

public class CheckImports {
    public static void main(String[] args) throws Exception {
        OWLOntologyManager manager = OWLManager.createOWLOntologyManager();
        manager.addIRIMapper(new SimpleIRIMapper(IRI.create(args[1]), IRI.create(new File(args[2]))));
        OWLOntology ontology = manager.loadOntologyFromOntologyDocument(new File(args[0]));
        System.out.println("imports=" + ontology.getImports().size());
        System.out.println("rules=" + ontology.getAxiomCount(AxiomType.SWRL_RULE));
        int violations = 0;
        for (OWLProfileViolation v : new OWL2DLProfile().checkOntology(ontology).getViolations()) {
            violations++;
            System.out.println("violation: " + v);
        }
        System.out.println("violations=" + violations);
        System.out.println("consistent=" + new Reasoner(new Configuration(), ontology).isConsistent());
    }
}
