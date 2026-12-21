import { useParams } from "react-router";

import SkillsCatalog from "./components/skills-catalog";

export default function SkillsRoute() {
  const { contributor = null } = useParams();

  return <SkillsCatalog contributor={contributor} />;
}
