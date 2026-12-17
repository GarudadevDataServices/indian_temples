export interface TempleRecord {
  temple_id: number;
  temple_name: string;
  temple_name_in_local_lang: string | null;
  god_name: string;
  primary_deity: string;
  category_id: number | null;
  description: string | null;
  interesting_facts: string[];
  district: string | null;
  state: string;
  pincode: string | null;
  latitude: number;
  longitude: number;
  importance_rating: number | null;
  wiki_link: string | null;
  created_at: string;
  category_name: string | null;
  category_color: string | null;
  category_description: string | null;
  category_believed_by: string | null;
  category_wiki_link: string | null;
}

export interface CategoryRecord {
  category_id: number;
  category_name: string;
  color_code: string | null;
  description: string | null;
  believed_by: string | null;
  temple_count: number | null;
  wiki_link: string | null;
}
