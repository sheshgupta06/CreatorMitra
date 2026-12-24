"use client";

import { useEffect, useState } from "react";

import { Button, StatusAlert } from "@/components/ui";
import { instagramApi } from "@/lib/instagram-api";
import {
  getInstagramCallbackErrorMessage,
  getInstagramCallbackMessage,
  getInstagramConnectionErrorMessage,
  getSafeMetaAuthorizationUrl,
  parseInstagramCallbackErrorCode,
  parseInstagramCallbackResult,
  stripInstagramCallbackParameters,
} from "@/lib/instagram-connection-ui";
import type {
  InstagramCallbackErrorCode,
  InstagramCallbackResult,
} from "@/lib/instagram-types";

export function InstagramCallbackNotice() {
  const [result, setResult] = useState<InstagramCallbackResult | null>(null);
  const [errorCode, setErrorCode] = useState<InstagramCallbackErrorCode | null>(null);
  const [retrying, setRetrying] = useState(false);
  const [retryError, setRetryError] = useState<string | null>(null);

  useEffect(() => {
    const callbackResult = parseInstagramCallbackResult(window.location.search);
    if (!callbackResult) {
      return;
    }

    setResult(callbackResult);
    setErrorCode(parseInstagramCallbackErrorCode(window.location.search));
    window.history.replaceState(
      window.history.state,
      "",
      stripInstagramCallbackParameters(new URL(window.location.href))
    );
  }, []);

  if (!result) {
    return null;
  }

  const message =
    result === "error" && errorCode
      ? getInstagramCallbackErrorMessage(errorCode)
      : getInstagramCallbackMessage(result);
  const retryConnection = async () => {
    setRetrying(true);
    setRetryError(null);
    try {
      const response = await instagramApi.startConnection();
      window.location.assign(getSafeMetaAuthorizationUrl(response.authorization_url));
    } catch (error) {
      setRetryError(getInstagramConnectionErrorMessage(error));
      setRetrying(false);
    }
  };

  return (
    <>
      <StatusAlert
        tone={message.tone}
        title={message.title}
        description={message.description}
        action={
          message.actionLabel ? (
            <Button
              variant="outline"
              size="sm"
              disabled={retrying}
              onClick={() => void retryConnection()}
            >
              {retrying ? "Starting..." : message.actionLabel}
            </Button>
          ) : undefined
        }
      />
      {retryError ? (
        <StatusAlert
          tone="error"
          title="Unable to restart Instagram authorization"
          description={retryError}
        />
      ) : null}
    </>
  );
}
