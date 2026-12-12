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

export type Booking = {
  id: string;
  tickets: number;
  unit_price_paise: number;
  total_price_paise: number;
  status: "confirmed" | "cancelled";
  cancellation_reason: "user" | "event_cancelled" | null;
  created_at: string;
  cancelled_at: string | null;
  event: Pick<EventItem, "id" | "code" | "name" | "venue" | "starts_at">;
};
