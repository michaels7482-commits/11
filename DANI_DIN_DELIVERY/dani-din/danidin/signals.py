"""Explainable, deterministic scout scoring; it does not claim model reasoning."""
import re


def terms(text): return set(re.findall(r"[\w\u0590-\u05ff]{2,}",text.lower()))


class Scout:
    name = "research"
    def assess(self, mission, title, text, novel):
        query = terms(mission["title"]+" "+mission["outcome"])
        common = sorted(query & terms(title+" "+text))
        relevance = min(1,len(common)/max(1,len(query)))
        score = round(100*(.60*relevance+.20*float(novel)+.10+.10),2)
        return score, dict(role=self.name,method="deterministic lexical relevance + provenance + reversibility",
                           weights=dict(relevance=.60,novelty=.20,provenance=.10,reversibility=.10),
                           relevance=relevance,matched_terms=common,novel=bool(novel),
                           source_observed=True,claims_independently_verified=False,
                           urgency="UNKNOWN: no deadline inferred",next_action="Review the original evidence locally")


class OpportunityScout(Scout):
    name = "opportunity"
    def assess(self,*args):
        score, reasons=super().assess(*args)
        text=args[2].lower()
        reasons["opportunity_terms"]=[x for x in ("open source","release","beta","grant","קוד פתוח","הזדמנות") if x in text]
        return score,reasons


class CuratorScout(Scout):
    name = "curator"
    def assess(self,*args):
        score,reasons=super().assess(*args)
        reasons["content_length"] = len(args[2])
        reasons["dedupe"] = "source ID + SHA256; cross-mission evidence reused"
        return score,reasons


SCOUTS = {s.name:s for s in (Scout(),OpportunityScout(),CuratorScout())}
