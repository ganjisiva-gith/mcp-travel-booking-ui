import { Component, OnInit } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { BookingService } from './services/booking.service';
import {
  City,
  Flight,
  FlightConfirmation,
  Hotel,
  HotelConfirmation,
} from './models/booking.models';

type Step = 'search' | 'flights' | 'hotels' | 'confirm' | 'done';

@Component({
  selector: 'app-root',
  standalone: true,
  imports: [CommonModule, FormsModule],
  templateUrl: './app.component.html',
  styleUrl: './app.component.css',
})
export class AppComponent implements OnInit {
  step: Step = 'search';

  // Reference data
  cities: City[] = [];
  routes: Record<string, string[]> = {};
  availableDates: Record<string, string[]> = {};

  // Trip search form
  origin = '';
  destination = '';
  travelDate = '';
  travelerName = '';
  email = '';
  nights = 2;

  // Flight step
  flights: Flight[] = [];
  selectedFlight: Flight | null = null;
  flightConfirmation: FlightConfirmation | null = null;

  // Hotel step
  hotels: Hotel[] = [];
  selectedHotel: Hotel | null = null;
  hotelConfirmation: HotelConfirmation | null = null;
  checkinDate = '';
  checkoutDate = '';

  // Email step
  emailStatus: 'idle' | 'sending' | 'sent' | 'error' = 'idle';
  emailError = '';

  // Shared UI state
  loading = false;
  errorMessage = '';

  constructor(private booking: BookingService) {}

  ngOnInit(): void {
    this.booking.getCities().subscribe({
      next: (res) => {
        this.cities = res.cities;
        this.routes = res.routes;
        this.availableDates = res.available_dates;
      },
      error: () => {
        this.errorMessage =
          'Could not reach the booking API. Make sure the backend is running on http://localhost:8000 (see README).';
      },
    });
  }

  cityName(code: string): string {
    return this.cities.find((c) => c.code === code)?.name ?? code;
  }

  get possibleDestinations(): string[] {
    return this.origin ? this.routes[this.origin] ?? [] : [];
  }

  get possibleDates(): string[] {
    if (!this.origin || !this.destination) return [];
    return this.availableDates[`${this.origin}-${this.destination}`] ?? [];
  }

  onOriginChange(): void {
    this.destination = '';
    this.travelDate = '';
  }

  onDestinationChange(): void {
    this.travelDate = '';
  }

  get canSearchFlights(): boolean {
    return !!(this.origin && this.destination && this.travelDate && this.travelerName && this.email);
  }

  // ---------------- Step 1: search flights ----------------
  searchFlights(): void {
    if (!this.canSearchFlights) return;
    this.loading = true;
    this.errorMessage = '';
    this.selectedFlight = null;
    this.booking.searchFlights(this.origin, this.destination, this.travelDate).subscribe({
      next: (res) => {
        this.flights = res.flights ?? [];
        this.loading = false;
        this.step = 'flights';
        if (!this.flights.length) {
          this.errorMessage = 'No flights found for that route/date.';
        }
      },
      error: (err) => {
        this.loading = false;
        this.errorMessage = err?.error?.detail || 'Failed to search flights.';
      },
    });
  }

  selectFlight(flight: Flight): void {
    this.selectedFlight = flight;
  }

  confirmFlightBooking(): void {
    if (!this.selectedFlight) return;
    this.loading = true;
    this.errorMessage = '';
    this.booking.bookFlight(this.selectedFlight.flight_id, this.travelerName).subscribe({
      next: (conf) => {
        this.flightConfirmation = conf;
        this.loading = false;
        // Prefill hotel dates: check-in = flight arrival date, check-out = +N nights
        this.checkinDate = conf.date;
        this.checkoutDate = this.addDays(conf.date, this.nights);
        this.step = 'hotels';
        this.searchHotels();
      },
      error: (err) => {
        this.loading = false;
        this.errorMessage = err?.error?.detail || 'Flight booking failed.';
      },
    });
  }

  // ---------------- Step 2: search / book hotels ----------------
  onNightsChange(): void {
    if (this.checkinDate) {
      this.checkoutDate = this.addDays(this.checkinDate, this.nights);
    }
  }

  searchHotels(): void {
    if (!this.flightConfirmation) return;
    this.loading = true;
    this.errorMessage = '';
    this.selectedHotel = null;
    this.booking
      .searchHotels(this.flightConfirmation.destination, this.checkinDate, this.checkoutDate)
      .subscribe({
        next: (res) => {
          this.hotels = res.hotels ?? [];
          this.loading = false;
          if (!this.hotels.length) {
            this.errorMessage = 'No hotels found for that city/date range.';
          }
        },
        error: (err) => {
          this.loading = false;
          this.errorMessage = err?.error?.detail || 'Failed to search hotels.';
        },
      });
  }

  selectHotel(hotel: Hotel): void {
    this.selectedHotel = hotel;
  }

  confirmHotelBooking(): void {
    if (!this.selectedHotel) return;
    this.loading = true;
    this.errorMessage = '';
    this.booking
      .bookHotel(this.selectedHotel.hotel_id, this.travelerName, this.checkinDate, this.checkoutDate)
      .subscribe({
        next: (conf) => {
          this.hotelConfirmation = conf;
          this.loading = false;
          this.step = 'confirm';
        },
        error: (err) => {
          this.loading = false;
          this.errorMessage = err?.error?.detail || 'Hotel booking failed.';
        },
      });
  }

  // ---------------- Step 3: email confirmation ----------------
  get totalCost(): number {
    return (this.flightConfirmation?.price_usd ?? 0) + (this.hotelConfirmation?.total_price_usd ?? 0);
  }

  sendConfirmation(): void {
    if (!this.flightConfirmation || !this.hotelConfirmation) return;
    this.emailStatus = 'sending';
    this.emailError = '';
    this.booking
      .sendConfirmationEmail(this.email, this.travelerName, this.flightConfirmation, this.hotelConfirmation)
      .subscribe({
        next: () => {
          this.emailStatus = 'sent';
          this.step = 'done';
        },
        error: (err) => {
          this.emailStatus = 'error';
          this.emailError =
            err?.error?.detail ||
            'Failed to send email. Check the SMTP settings in your .env file (see README).';
        },
      });
  }

  startOver(): void {
    this.step = 'search';
    this.flights = [];
    this.hotels = [];
    this.selectedFlight = null;
    this.selectedHotel = null;
    this.flightConfirmation = null;
    this.hotelConfirmation = null;
    this.emailStatus = 'idle';
    this.errorMessage = '';
  }

  backToFlights(): void {
    this.step = 'flights';
  }

  private addDays(dateStr: string, days: number): string {
    const [y, m, d] = dateStr.split('-').map(Number);
    const date = new Date(Date.UTC(y, m - 1, d));
    date.setUTCDate(date.getUTCDate() + days);
    return date.toISOString().slice(0, 10);
  }
}
