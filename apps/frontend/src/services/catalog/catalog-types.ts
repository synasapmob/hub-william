export interface CatalogCollectionFile {
  path: string;
  url: string;
  name: string;
  title: string;
  description: string;
  source: string;
}

export interface CatalogCollection {
  id: string;
  /** The GitHub login of whoever contributed it, or `default` for what Hub William ships. */
  contributor: string;
  label: string;
  summary: string;
  files: CatalogCollectionFile[];
}

export interface CatalogArchive {
  name: string;
  url: string;
}
