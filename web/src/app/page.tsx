import TempleExplorer from "@/components/TempleExplorer";
import { getAllCategories, getAllTemples } from "@/lib/db";

export default function HomePage() {
  const temples = getAllTemples();
  const categories = getAllCategories();

  return <TempleExplorer initialTemples={temples} categories={categories} />;
}
