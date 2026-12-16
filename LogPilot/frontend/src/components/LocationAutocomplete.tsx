import { useEffect, useId, useState } from "react";
import type { KeyboardEvent } from "react";
import { useQuery } from "@tanstack/react-query";
import type { LucideIcon } from "lucide-react";

import { apiGet } from "../api/client";
import { errorMessage } from "../lib/format";

interface LocationSearchResponse {
  results: string[];
}

interface LocationAutocompleteProps {
  label: string;
  name: string;
  placeholder: string;
  icon: LucideIcon;
  value: string;
  onChange: (value: string) => void;
  onBlur: () => void;
  inputRef: (element: HTMLInputElement | null) => void;
  error?: string;
}

export function LocationAutocomplete({
  label,
  name,
  placeholder,
  icon: Icon,
  value,
  onChange,
  onBlur,
  inputRef,
  error,
}: LocationAutocompleteProps) {
  const generatedId = useId();
  const inputId = `${generatedId}-input`;
  const listId = `${generatedId}-suggestions`;
  const errorId = `${generatedId}-error`;
  const normalizedValue = value.trim();
  const [debouncedValue, setDebouncedValue] = useState(normalizedValue);
  const [isFocused, setIsFocused] = useState(false);
  const [isOpen, setIsOpen] = useState(false);
  const [activeIndex, setActiveIndex] = useState(-1);

  useEffect(() => {
    const timeout = window.setTimeout(() => {
      setDebouncedValue(normalizedValue);
    }, 300);
    return () => window.clearTimeout(timeout);
  }, [normalizedValue]);

  const shouldShowSuggestions =
    isFocused && isOpen && normalizedValue.length >= 2;
  const isWaitingForDebounce = normalizedValue !== debouncedValue;
  const locationQuery = useQuery({
    queryKey: ["location-suggestions", debouncedValue],
    queryFn: () =>
      apiGet<LocationSearchResponse>(
        `/locations/search/?q=${encodeURIComponent(debouncedValue)}`,
      ),
    enabled: shouldShowSuggestions && !isWaitingForDebounce,
    staleTime: 60_000,
    retry: false,
  });
  const suggestions = locationQuery.data?.results ?? [];
  const isSearching = isWaitingForDebounce || locationQuery.isFetching;

  function chooseSuggestion(suggestion: string) {
    onChange(suggestion);
    setActiveIndex(-1);
    setIsOpen(false);
    setIsFocused(false);
  }

  function handleKeyDown(event: KeyboardEvent<HTMLInputElement>) {
    if (event.key === "ArrowDown" && suggestions.length > 0) {
      event.preventDefault();
      setIsOpen(true);
      setActiveIndex((index) => (index + 1) % suggestions.length);
    } else if (event.key === "ArrowUp" && suggestions.length > 0) {
      event.preventDefault();
      setIsOpen(true);
      setActiveIndex((index) =>
        index <= 0 ? suggestions.length - 1 : index - 1,
      );
    } else if (
      event.key === "Enter" &&
      shouldShowSuggestions &&
      activeIndex >= 0 &&
      suggestions[activeIndex]
    ) {
      event.preventDefault();
      chooseSuggestion(suggestions[activeIndex]);
    } else if (event.key === "Escape") {
      setIsOpen(false);
      setActiveIndex(-1);
    }
  }

  return (
    <div className="field location-autocomplete">
      <label className="location-autocomplete-label" htmlFor={inputId}>
        {label}
      </label>
      <div className="location-autocomplete-control">
        <div className="input-with-icon">
          <Icon size={17} aria-hidden="true" />
          <input
            id={inputId}
            name={name}
            ref={inputRef}
            value={value}
            placeholder={placeholder}
            autoComplete="off"
            role="combobox"
            aria-autocomplete="list"
            aria-expanded={shouldShowSuggestions}
            aria-controls={shouldShowSuggestions ? listId : undefined}
            aria-activedescendant={
              activeIndex >= 0 ? `${listId}-option-${activeIndex}` : undefined
            }
            aria-invalid={Boolean(error)}
            aria-describedby={error ? errorId : undefined}
            onChange={(event) => {
              onChange(event.target.value);
              setActiveIndex(-1);
              setIsOpen(true);
            }}
            onFocus={() => {
              setIsFocused(true);
              setIsOpen(true);
            }}
            onBlur={() => {
              onBlur();
              setIsFocused(false);
              setIsOpen(false);
              setActiveIndex(-1);
            }}
            onKeyDown={handleKeyDown}
          />
        </div>
        {shouldShowSuggestions && (
          <div
            className="location-suggestion-menu"
            id={listId}
            role="listbox"
            aria-busy={isSearching}
          >
            {isSearching ? (
              <div className="location-suggestion-status" role="option" aria-disabled="true">
                Searching worldwide locations…
              </div>
            ) : locationQuery.isError ? (
              <div className="location-suggestion-status location-suggestion-error" role="option" aria-disabled="true">
                {errorMessage(locationQuery.error)}
              </div>
            ) : suggestions.length > 0 ? (
              suggestions.map((suggestion, index) => (
                <button
                  className="location-suggestion-option"
                  id={`${listId}-option-${index}`}
                  key={suggestion}
                  type="button"
                  role="option"
                  aria-selected={index === activeIndex}
                  onMouseDown={(event) => event.preventDefault()}
                  onClick={() => chooseSuggestion(suggestion)}
                >
                  <Icon size={15} aria-hidden="true" />
                  <span>{suggestion}</span>
                </button>
              ))
            ) : (
              <div className="location-suggestion-status" role="option" aria-disabled="true">
                No matching locations found.
              </div>
            )}
          </div>
        )}
      </div>
      {error && (
        <small className="field-error" id={errorId}>
          {error}
        </small>
      )}
    </div>
  );
}
