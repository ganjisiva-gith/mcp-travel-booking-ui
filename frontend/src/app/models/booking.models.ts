export interface City {
  code: string;
  name: string;
}

export interface CitiesResponse {
  cities: City[];
  routes: Record<string, string[]>;
  available_dates: Record<string, string[]>;
}

export interface Flight {
  flight_id: string;
  airline: string;
  origin: string;
  destination: string;
  date: string;
  departure_time: string;
  arrival_time: string;
  price_usd: number;
  seats_available: number;
}

export interface FlightSearchResponse {
  status: string;
  flights: Flight[];
}

export interface FlightConfirmation {
  status: string;
  confirmation_code: string;
  passenger_name: string;
  flight_id: string;
  airline: string;
  origin: string;
  destination: string;
  date: string;
  departure_time: string;
  arrival_time: string;
  price_usd: number;
}

export interface Hotel {
  hotel_id: string;
  name: string;
  city: string;
  rating: number;
  price_per_night_usd: number;
  rooms_available: number;
  amenities: string[];
}

export interface HotelSearchResponse {
  status: string;
  checkin: string;
  checkout: string;
  hotels: Hotel[];
}

export interface HotelConfirmation {
  status: string;
  confirmation_code: string;
  guest_name: string;
  hotel_id: string;
  hotel_name: string;
  city: string;
  checkin: string;
  checkout: string;
  nights: number;
  price_per_night_usd: number;
  total_price_usd: number;
}

export interface EmailConfirmationResult {
  status: string;
  to?: string;
  subject?: string;
  message?: string;
}
