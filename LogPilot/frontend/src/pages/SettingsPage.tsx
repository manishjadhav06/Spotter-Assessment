import { zodResolver } from "@hookform/resolvers/zod";
import { Check, Moon, Sun, Truck, UserRound } from "lucide-react";
import { useEffect, useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { apiGet, apiPut } from "../api/client";
import { Card, ErrorNotice, LoadingState, PageHeading } from "../components/ui";
import { useUiStore } from "../stores/uiStore";
import type { DriverProfile } from "../types/api";

const profileSchema = z.object({
  truck_number: z.string().max(50),
  trailer_number: z.string().max(50),
  carrier_name: z.string().max(150),
  carrier_address: z.string().max(255),
  home_terminal_timezone: z.string().min(1).max(64),
  hos_day_start: z.string().regex(/^\d{2}:\d{2}$/),
  current_cycle_hours: z.coerce.number().min(0).max(70),
});

type ProfileFormValues = z.input<typeof profileSchema>;
type ProfileValues = z.output<typeof profileSchema>;

export function SettingsPage() {
  const queryClient = useQueryClient();
  const theme = useUiStore((state) => state.theme);
  const setTheme = useUiStore((state) => state.setTheme);
  const [saved, setSaved] = useState(false);
  const profileQuery = useQuery({
    queryKey: ["driver-profile"],
    queryFn: () => apiGet<DriverProfile>("/drivers/me/"),
  });
  const {
    register,
    handleSubmit,
    reset,
    formState: { errors },
  } = useForm<ProfileFormValues, unknown, ProfileValues>({
    resolver: zodResolver(profileSchema),
    defaultValues: {
      truck_number: "",
      trailer_number: "",
      carrier_name: "",
      carrier_address: "",
      home_terminal_timezone: "UTC",
      hos_day_start: "05:30",
      current_cycle_hours: 0,
    },
  });

  useEffect(() => {
    if (!profileQuery.data) return;
    reset({
      truck_number: profileQuery.data.truck_number,
      trailer_number: profileQuery.data.trailer_number,
      carrier_name: profileQuery.data.carrier_name,
      carrier_address: profileQuery.data.carrier_address,
      home_terminal_timezone: profileQuery.data.home_terminal_timezone,
      hos_day_start: profileQuery.data.hos_day_start.slice(0, 5),
      current_cycle_hours: Number(profileQuery.data.current_cycle_hours),
    });
  }, [profileQuery.data, reset]);

  const updateMutation = useMutation({
    mutationFn: (values: ProfileValues) =>
      apiPut<DriverProfile>("/drivers/me/", values),
    onSuccess: async (profile) => {
      queryClient.setQueryData(["driver-profile"], profile);
      setSaved(true);
      window.setTimeout(() => setSaved(false), 2500);
    },
  });

  if (profileQuery.isPending) return <LoadingState label="Loading your settings" />;
  if (profileQuery.isError) {
    return <ErrorNotice message={profileQuery.error.message} onRetry={() => void profileQuery.refetch()} />;
  }

  return (
    <div className="page-stack">
      <PageHeading
        eyebrow="PREFERENCES"
        title="Settings"
        description="Keep your driver details current and tune your workspace."
      />
      {updateMutation.isError && <ErrorNotice message={updateMutation.error.message} />}
      <div className="settings-layout">
        <Card className="settings-profile-card">
          <div className="settings-section-head">
            <span className="settings-section-icon"><Truck size={18} /></span>
            <div><h2>Driver profile</h2><p>These details appear on generated ELD logs and future route schedules.</p></div>
          </div>
          <form className="settings-form" onSubmit={handleSubmit((values) => updateMutation.mutate(values))}>
            <div className="settings-readonly">
              <UserRound size={17} />
              <div><span>Account name</span><strong>{profileQuery.data.user.name}</strong></div>
              <div><span>Email</span><strong>{profileQuery.data.user.email}</strong></div>
            </div>
            <div className="form-grid-two">
              <label className="field">
                <span>Carrier name</span>
                <input placeholder="Company or carrier" {...register("carrier_name")} />
                {errors.carrier_name && <small className="field-error">{errors.carrier_name.message}</small>}
              </label>
              <label className="field">
                <span>Carrier office address</span>
                <input placeholder="Street, city, state, ZIP" {...register("carrier_address")} />
                {errors.carrier_address && <small className="field-error">{errors.carrier_address.message}</small>}
              </label>
              <label className="field">
                <span>Truck number</span>
                <input placeholder="e.g. TRK-104" {...register("truck_number")} />
                {errors.truck_number && <small className="field-error">{errors.truck_number.message}</small>}
              </label>
              <label className="field">
                <span>Trailer number</span>
                <input placeholder="e.g. TRL-82" {...register("trailer_number")} />
                {errors.trailer_number && <small className="field-error">{errors.trailer_number.message}</small>}
              </label>
              <label className="field">
                <span>Current cycle hours</span>
                <div className="cycle-input-wrap">
                  <input type="number" min="0" max="70" step="0.25" {...register("current_cycle_hours")} />
                  <span>of 70h</span>
                </div>
                {errors.current_cycle_hours && <small className="field-error">{errors.current_cycle_hours.message}</small>}
              </label>
              <label className="field">
                <span>Home-terminal timezone</span>
                <input
                  placeholder="America/New_York"
                  {...register("home_terminal_timezone")}
                />
                <small className="field-hint">Use an IANA zone such as America/New_York.</small>
                {errors.home_terminal_timezone && <small className="field-error">{errors.home_terminal_timezone.message}</small>}
              </label>
              <label className="field">
                <span>HOS log-day start</span>
                <input type="time" {...register("hos_day_start")} />
                <small className="field-hint">The carrier-designated start in the home-terminal timezone.</small>
                {errors.hos_day_start && <small className="field-error">{errors.hos_day_start.message}</small>}
              </label>
            </div>
            <div className="settings-form-footer">
              <span>Changes update your driver profile.</span>
              <button className="button button-primary button-small" disabled={updateMutation.isPending}>
                {saved ? <><Check size={15} /> Saved</> : updateMutation.isPending ? "Saving…" : "Save profile"}
              </button>
            </div>
          </form>
        </Card>

        <Card className="appearance-card">
          <div className="settings-section-head">
            <span className="settings-section-icon settings-section-icon-violet"><Sun size={18} /></span>
            <div><h2>Appearance</h2><p>Choose the look that works for your route desk.</p></div>
          </div>
          <div className="theme-options">
            <button
              className={`theme-option${theme === "light" ? " theme-option-active" : ""}`}
              onClick={() => setTheme("light")}
              aria-pressed={theme === "light"}
            >
              <span className="theme-preview theme-preview-light"><i /><i /><i /></span>
              <span><Sun size={15} /> Light</span>
            </button>
            <button
              className={`theme-option${theme === "dark" ? " theme-option-active" : ""}`}
              onClick={() => setTheme("dark")}
              aria-pressed={theme === "dark"}
            >
              <span className="theme-preview theme-preview-dark"><i /><i /><i /></span>
              <span><Moon size={15} /> Dark</span>
            </button>
          </div>
          <p className="settings-hint">Your preference is saved in this browser.</p>
        </Card>
      </div>
    </div>
  );
}
