import re
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SKILL_ROOT = ROOT / "skills" / "analyze-project-claims"


def _normalized(path: Path) -> str:
    return " ".join(path.read_text(encoding="utf-8").split())


class SkillRoutingTests(unittest.TestCase):
    def setUp(self) -> None:
        self.skill = _normalized(SKILL_ROOT / "SKILL.md")
        self.guide = _normalized(SKILL_ROOT / "references" / "skill-routing.md")

    def test_skill_links_routing_guide_and_returns_a_handoff(self) -> None:
        self.assertIn("(references/skill-routing.md)", self.skill)
        self.assertIn("5. recommended repair or next experiment, with its skill handoff;", self.skill)
        description = re.search(r"^description: (.*)$", (SKILL_ROOT / "SKILL.md").read_text(encoding="utf-8"), re.M)
        self.assertIsNotNone(description)
        self.assertIn("matching installed skill", description.group(1))
        self.assertLessEqual(len(description.group(1)), 1024)

    def test_routing_keeps_authority_and_loop_limits(self) -> None:
        self.assertIn("Routing never widens authority", self.skill)
        self.assertIn("one hop only", self.skill)
        self.assertIn("does not continue the repair loop", self.skill)
        # The repair loop's recursion ban stays in force.
        self.assertIn("Do not invoke another skill recursively", self.skill)
        self.assertIn("Routing never widens authority.", self.guide)
        self.assertIn("never invoke a name that is not listed", self.guide)
        self.assertIn("must not invoke `analyze-project-claims` again", self.guide)
        self.assertIn("Route each recommended action at most once per audit", self.guide)
        self.assertIn("explicit approval", self.guide)

    def test_skill_body_stays_under_500_lines(self) -> None:
        lines = (SKILL_ROOT / "SKILL.md").read_text(encoding="utf-8").splitlines()
        closing = lines.index("---", 1)
        self.assertLess(len(lines) - closing - 1, 500)

    def test_routed_results_are_evidence_not_acceptance(self) -> None:
        self.assertIn("result is new evidence, not acceptance", self.guide)
        self.assertIn("does not by itself promote a claim", self.guide)
        self.assertIn("reclassify the affected claims", self.guide)

    def test_routing_table_covers_core_actions(self) -> None:
        for purpose in (
            "root cause",
            "code-review skill",
            "security review skill",
            "QA skill",
            "plan review skill",
            "research monitoring skill",
            "manuscript skill",
            "ship/deploy skill",
        ):
            self.assertIn(purpose, self.guide)
        self.assertIn(
            "next action | skill | invoked or recommended | reason | result or request to run",
            self.guide,
        )

    def test_routing_guide_is_packaged(self) -> None:
        manifest = (SKILL_ROOT / "references" / "package-manifest.json").read_text(encoding="utf-8")
        self.assertIn('"references/skill-routing.md"', manifest)


if __name__ == "__main__":
    unittest.main()
