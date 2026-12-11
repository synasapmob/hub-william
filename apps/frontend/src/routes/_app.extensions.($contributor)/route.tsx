import { useParams } from "react-router";

import ExtensionsCatalog from "./extensions-catalog";

export default function ExtensionsRoute() {
  const { contributor = null } = useParams();

  return <ExtensionsCatalog contributor={contributor} />;
}
