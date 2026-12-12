/** Shapes returned by the backend API. Times are ISO strings in UTC. */

export type Category = "concert" | "conference" | "sports" | "theatre" | "other";

export const CATEGORIES: Category[] = ["concert", "conference", "sports", "theatre", "other"];

export type EventItem = {
  id: string;
  code: string;
  name: string;
  venue: string;
  category: Category;
  starts_at: string;
  price_paise: number;
  total_seats: number;
  available_seats: number;
};

export type EventPage = {
  items: EventItem[];
  total: number;
  page: number;
  page_size: number;
};
