export type DecimalValue = string | number;

export type UserRole = "driver" | "dispatcher" | "admin";

export interface User {
  id: number;
  email: string;
  name: string;
  role: UserRole;
  is_active?: boolean;
}

export interface DriverProfile {
  id: number;
  user: User;
  truck_number: string;
  trailer_number: string;
  carrier_name: string;
  carrier_address: string;
  home_terminal_timezone: string;
  hos_day_start: string;
  current_cycle_hours: DecimalValue;
}

export interface RouteSegment {
  distance_meters: number;
  duration_seconds: number;
}

export interface RouteSummary {
  distance_meters?: number;
  duration_seconds?: number;
}

export interface Route {
  id: number;
  provider: string;
  geometry: string;
  schedule_start_at: string | null;
  schedule_timezone: string;
  schedule_day_start: string;
  distance_miles: DecimalValue;
  duration_hours: DecimalValue;
  estimated_departure_at: string | null;
  estimated_arrival_at: string | null;
  provider_response: {
    summary?: RouteSummary;
    segments?: RouteSegment[];
  };
}

export type StopType = "fuel" | "break" | "overnight" | "pickup" | "dropoff";

export interface Stop {
  id: number;
  stop_type: StopType;
  sequence: number;
  name: string;
  address: string;
  latitude: DecimalValue | null;
  longitude: DecimalValue | null;
  miles_from_start: DecimalValue | null;
  arrival_at: string | null;
  departure_at: string | null;
  duration_minutes: number;
}

export interface HosScheduleEvent {
  activity: string;
  duty_status: "off_duty" | "sleeper" | "driving" | "on_duty";
  start_hour: number;
  end_hour: number;
  duration_hours: number;
  route_leg_index?: number;
}

export interface HosAnalysis {
  planned_driving_hours: DecimalValue;
  longest_duty_window_hours: DecimalValue;
  remaining_driving_hours: DecimalValue;
  remaining_cycle_hours: DecimalValue;
  required_break_count: number;
  required_overnight_rest_count: number;
  cycle_restart_count: number;
  is_compliant: boolean;
  violations: string[];
  schedule: HosScheduleEvent[];
}

export interface Trip {
  id: string;
  created_by: number;
  current_location: string;
  pickup_location: string;
  dropoff_location: string;
  shipping_document_numbers: string;
  shipper_commodity: string;
  cycle_hours_used: DecimalValue;
  status: "draft" | "planned" | "in_progress" | "completed" | "cancelled";
  driver: DriverProfile | null;
  route?: Route | null;
  hos_analysis?: HosAnalysis | null;
  stops: Stop[];
  created_at: string;
  updated_at: string;
}

export interface DutyEvent {
  id: number;
  sequence: number;
  status: "off_duty" | "sleeper" | "driving" | "on_duty";
  start_at: string;
  end_at: string;
  location: string;
  location_is_manual: boolean;
  remarks: string;
}

export interface DailyLog {
  id: number;
  trip: string;
  driver: DriverProfile | null;
  log_date: string;
  timezone_name: string;
  day_start: string;
  driver_name: string;
  carrier_name: string;
  carrier_address: string;
  truck_number: string;
  trailer_number: string;
  shipping_document_numbers: string;
  shipper_commodity: string;
  total_miles: DecimalValue;
  total_drive_hours: DecimalValue;
  total_on_duty_hours: DecimalValue;
  total_off_duty_hours: DecimalValue;
  total_sleeper_hours: DecimalValue;
  cycle_hours_remaining: DecimalValue | null;
  cycle_recap: Record<string, number>;
  duty_events: DutyEvent[];
}

export interface DashboardSummary {
  trips: number;
  drivers: number;
  miles: number;
  compliance_score: number;
}

export interface PaginatedResponse<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

export interface AuthTokens {
  access: string;
  refresh: string;
}
