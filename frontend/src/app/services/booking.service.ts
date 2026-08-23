import { Injectable } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';
import { environment } from '../../environments/environment';
import {
  CitiesResponse,
  FlightSearchResponse,
  FlightConfirmation,
  HotelSearchResponse,
  HotelConfirmation,
  EmailConfirmationResult,
} from '../models/booking.models';

@Injectable({ providedIn: 'root' })
export class BookingService {
  private readonly base = environment.apiUrl;

  constructor(private http: HttpClient) {}

  getCities(): Observable<CitiesResponse> {
    return this.http.get<CitiesResponse>(`${this.base}/cities`);
  }

  searchFlights(origin: string, destination: string, date: string): Observable<FlightSearchResponse> {
    return this.http.get<FlightSearchResponse>(`${this.base}/flights`, {
      params: { origin, destination, date },
    });
  }

  bookFlight(flight_id: string, passenger_name: string): Observable<FlightConfirmation> {
    return this.http.post<FlightConfirmation>(`${this.base}/flights/book`, {
      flight_id,
      passenger_name,
    });
  }

  searchHotels(city: string, checkin: string, checkout: string): Observable<HotelSearchResponse> {
    return this.http.get<HotelSearchResponse>(`${this.base}/hotels`, {
      params: { city, checkin, checkout },
    });
  }

  bookHotel(
    hotel_id: string,
    guest_name: string,
    checkin: string,
    checkout: string
  ): Observable<HotelConfirmation> {
    return this.http.post<HotelConfirmation>(`${this.base}/hotels/book`, {
      hotel_id,
      guest_name,
      checkin,
      checkout,
    });
  }

  sendConfirmationEmail(
    to_email: string,
    traveler_name: string,
    flight: FlightConfirmation,
    hotel: HotelConfirmation
  ): Observable<EmailConfirmationResult> {
    return this.http.post<EmailConfirmationResult>(`${this.base}/email/send-confirmation`, {
      to_email,
      traveler_name,
      flight,
      hotel,
    });
  }
}
