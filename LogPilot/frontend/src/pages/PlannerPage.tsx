import { zodResolver } from "@hookform/resolvers/zod";
import { ArrowDown, ArrowRight, Check, Clock3, LocateFixed, MapPin, Route as RouteIcon, ShieldCheck } from "lucide-react";
import { useEffect, useState } from "react";
import { useController, useForm } from "react-hook-form";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, useNavigate } from "react-router-dom";
import { z } from "zod";

import { apiGet, apiPost } from "../api/client";
import { Card, ErrorNotice, PageHeading } from "../components/ui";
import { LocationAutocomplete } from "../components/LocationAutocomplete";
import { errorMessage } from "../lib/format";
import type { DriverProfile, Route, Stop } from "../types/api";

const plannerSchema = z.object({
  current_location: z.string().trim().min(2, "Enter a starting location."),
  pickup_location: z.string().trim().min(2, "Enter a pickup location."),
  dropoff_location: z.string().trim().min(2, "Enter a delivery location."),
  shipping_document_numbers: z.string().trim().max(255),
  shipper_commodity: z.string().trim().max(255),
  cycle_hours_used: z.coerce.number().min(0).max(70),
});

type PlannerFormValues = z.input<typeof plannerSchema>;
type PlannerValues = z.output<typeof plannerSchema>;

interface RoutePlanResponse {
  route: Route;
  fuel_stops: Stop[];
  rest_stops: Stop[];
  overnight_stops: Stop[];
}

export function PlannerPage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const profileQuery = useQuery({
    queryKey: ["driver-profile"],
    queryFn: () => apiGet<DriverProfile>("/drivers/me/"),
  });
  const [requestError, setRequestError] = useState("");
  const [createdTripId, setCreatedTripId] = useState("");
  const {
    register,
    control,
    handleSubmit,
    setValue,
    formState: { errors, isSubmitting },
  } = useForm<PlannerFormValues, unknown, PlannerValues>({
    resolver: zodResolver(plannerSchema),
    defaultValues: {
      current_location: "",
      pickup_location: "",
      dropoff_location: "",
      shipping_document_numbers: "",
      shipper_commodity: "",
      cycle_hours_used: 0,
    },
  });
  const currentLocationField = useController({
    control,
    name: "current_location",
  });
  const pickupLocationField = useController({
    control,
    name: "pickup_location",
  });
  const dropoffLocationField = useController({
    control,
    name: "dropoff_location",
  });

  useEffect(() => {
    if (!profileQuery.data) return;
    setValue(
      "cycle_hours_used",
      Number(profileQuery.data.current_cycle_hours),
      { shouldDirty: false },
    );
  }, [profileQuery.data, setValue]);

  async function onSubmit(values: PlannerValues) {
    setRequestError("");
    setCreatedTripId("");
    try {
      const created = await apiPost<{ trip_id: string }>("/trips/", values);
      setCreatedTripId(created.trip_id);
      try {
        await apiPost<RoutePlanResponse>(
          `/trips/${created.trip_id}/calculate-route/`,
          {},
        );
        await Promise.all([
          queryClient.invalidateQueries({ queryKey: ["trips"] }),
          queryClient.invalidateQueries({ queryKey: ["dashboard-summary"] }),
        ]);
      } catch (error) {
        setRequestError(
          `Your trip was saved, but route calculation did not finish: ${errorMessage(error)}`,
        );
        return;
      }
      navigate(`/trips/${created.trip_id}`);
    } catch (error) {
      setRequestError(errorMessage(error));
    }
  }

  return (
    <div className="page-stack">
      <PageHeading
        eyebrow="PLAN WITH PURPOSE"
        title="Build a trip plan"
        description="Add your route details. LogPilot will map the drive and plan HOS-aware stops."
      />

      <div className="planner-layout">
        <Card className="planner-form-card">
          <div className="planner-card-heading">
            <div className="step-number">01</div>
            <div>
              <h2>Trip details</h2>
              <p>Locations and cycle time shape your plan.</p>
            </div>
          </div>
          <form className="planner-form" onSubmit={handleSubmit(onSubmit)} noValidate>
            {profileQuery.isError && (
              <ErrorNotice
                title="Saved cycle hours couldn't be loaded"
                message="Verify your current cycle hours before submitting this plan."
                onRetry={() => void profileQuery.refetch()}
              />
            )}
            {requestError && (
              <div className="form-alert" role="alert">
                <strong>We couldn't complete the plan.</strong>
                <span>{requestError}</span>
                {createdTripId && (
                  <Link to={`/trips/${createdTripId}`} className="text-link">
                    Open saved trip <ArrowRight size={14} />
                  </Link>
                )}
              </div>
            )}

            <LocationAutocomplete
              label="Starting location"
              name={currentLocationField.field.name}
              placeholder="City, state or address"
              icon={LocateFixed}
              value={currentLocationField.field.value}
              onChange={currentLocationField.field.onChange}
              onBlur={currentLocationField.field.onBlur}
              inputRef={currentLocationField.field.ref}
              error={errors.current_location?.message}
            />

            <div className="location-connector" aria-hidden="true">
              <span />
              <ArrowDown size={14} />
              <span />
            </div>

            <LocationAutocomplete
              label="Pickup location"
              name={pickupLocationField.field.name}
              placeholder="Where the load begins"
              icon={MapPin}
              value={pickupLocationField.field.value}
              onChange={pickupLocationField.field.onChange}
              onBlur={pickupLocationField.field.onBlur}
              inputRef={pickupLocationField.field.ref}
              error={errors.pickup_location?.message}
            />

            <div className="location-connector" aria-hidden="true">
              <span />
              <ArrowDown size={14} />
              <span />
            </div>

            <LocationAutocomplete
              label="Delivery location"
              name={dropoffLocationField.field.name}
              placeholder="Final destination"
              icon={MapPin}
              value={dropoffLocationField.field.value}
              onChange={dropoffLocationField.field.onChange}
              onBlur={dropoffLocationField.field.onBlur}
              inputRef={dropoffLocationField.field.ref}
              error={errors.dropoff_location?.message}
            />

            <label className="field cycle-field">
              <span>Cycle hours already used</span>
              <div className="cycle-input-wrap">
                <Clock3 size={17} aria-hidden="true" />
                <input
                  type="number"
                  min="0"
                  max="70"
                  step="0.25"
                  {...register("cycle_hours_used")}
                  aria-invalid={Boolean(errors.cycle_hours_used)}
                />
                <span>of 70h</span>
              </div>
              {errors.cycle_hours_used && <small className="field-error">{errors.cycle_hours_used.message}</small>}
              <small className="field-hint">Your current 8-day cycle total.</small>
            </label>

            <section className="planner-shipment-section" aria-labelledby="shipment-details-title">
              <div>
                <h3 id="shipment-details-title">Shipment details</h3>
                <p>Optional information printed in the daily log report.</p>
              </div>
              <label className="field">
                <span>Shipping document number(s)</span>
                <input
                  placeholder="BOL or other shipping document numbers"
                  maxLength={255}
                  {...register("shipping_document_numbers")}
                />
                {errors.shipping_document_numbers && <small className="field-error">{errors.shipping_document_numbers.message}</small>}
              </label>
              <label className="field">
                <span>Shipper and commodity</span>
                <input
                  placeholder="Example: Acme Foods - frozen produce"
                  maxLength={255}
                  {...register("shipper_commodity")}
                />
                {errors.shipper_commodity && <small className="field-error">{errors.shipper_commodity.message}</small>}
              </label>
            </section>

            <div className="planner-rule-note">
              <ShieldCheck size={17} />
              <span>Plans use property-carrier HOS rules, including 11-hour driving and required breaks.</span>
            </div>
            <button className="button button-primary planner-submit" disabled={isSubmitting}>
              {isSubmitting ? (
                <>Calculating route <span className="button-spinner" /></>
              ) : (
                <>Calculate trip <ArrowRight size={17} /></>
              )}
            </button>
          </form>
        </Card>

        <div className="planner-side">
          <Card className="planner-map-card">
            <div className="planner-card-heading">
              <div className="step-number step-number-muted">02</div>
              <div>
                <h2>Your route, at a glance</h2>
                <p>The map and stop plan appear after calculation.</p>
              </div>
            </div>
            <div className="planner-map-placeholder">
              <div className="planner-grid-art" aria-hidden="true">
                <svg viewBox="0 0 640 330" fill="none">
                  <path d="M37 265C126 213 148 179 231 192C333 209 341 102 440 118C511 130 542 70 613 45" />
                  <path d="M18 219C115 177 180 231 264 201C357 168 370 142 462 158C534 170 559 128 632 113" />
                  <path d="M79 308C152 250 189 277 272 268C362 259 411 221 490 230C545 237 573 203 633 185" />
                  <circle cx="231" cy="192" r="7" />
                  <circle cx="440" cy="118" r="7" />
                  <circle cx="613" cy="45" r="7" />
                </svg>
              </div>
              <div className="planner-map-overlay">
                <span className="map-overlay-icon"><RouteIcon size={17} /></span>
                <strong>One route. A better rhythm.</strong>
                <span>Route distance, estimated arrival and compliant stops are calculated together.</span>
              </div>
              <div className="map-preview-pin pin-one"><i /></div>
              <div className="map-preview-pin pin-two"><i /></div>
              <div className="map-preview-pin pin-three"><i /></div>
            </div>
            <div className="route-preview-foot">
              <span><i className="route-line-key" /> Route path</span>
              <span><i className="route-stop-key" /> Planned stops</span>
            </div>
          </Card>

          <Card className="planner-process-card">
            <div className="process-icon"><Check size={18} /></div>
            <div>
              <strong>Route to daily log, connected</strong>
              <p>Stops, driving limits and daily log events use the same trip plan.</p>
            </div>
          </Card>
        </div>
      </div>
    </div>
  );
}
