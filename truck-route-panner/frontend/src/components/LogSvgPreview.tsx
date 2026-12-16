import { useEffect, useState } from "react";
import { useQuery } from "@tanstack/react-query";

import { apiBlob } from "../api/client";
import { ErrorNotice, LoadingState } from "./ui";

export function LogSvgPreview({ logId }: { logId: number }) {
  const [objectUrl, setObjectUrl] = useState<string | null>(null);
  const preview = useQuery({
    queryKey: ["log-svg", logId],
    queryFn: () => apiBlob(`/logs/${logId}/svg/`),
    staleTime: 60_000,
  });

  useEffect(() => {
    if (!preview.data) return;
    const url = URL.createObjectURL(preview.data);
    setObjectUrl(url);
    return () => URL.revokeObjectURL(url);
  }, [preview.data]);

  if (preview.isPending) return <LoadingState label="Rendering daily log" />;
  if (preview.isError) {
    return <ErrorNotice message={preview.error.message} onRetry={() => void preview.refetch()} />;
  }
  if (!objectUrl) return <LoadingState label="Preparing log preview" />;

  return (
    <div className="log-preview-frame">
      <img
        src={objectUrl}
        alt={`ELD daily duty status chart for log ${logId}`}
        className="log-preview-image"
      />
    </div>
  );
}
