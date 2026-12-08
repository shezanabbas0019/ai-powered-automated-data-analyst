
import React, { useEffect } from "react";
import "./toastNotification.css";

export default function ToastNotification({
  message,
  type = "success",
  onClose
}) {
  useEffect(() => {
    if (!message) return;

    const timer = setTimeout(() => {
      onClose();
    }, 4000);

    return () => clearTimeout(timer);
  }, [message, onClose]);

  if (!message) return null;

  const config = {
    success: {
      icon: "✓",
      title: "Success"
    },
    error: {
      icon: "!",
      title: "Something went wrong"
    },
    warning: {
      icon: "!",
      title: "Attention required"
    },
    info: {
      icon: "i",
      title: "Information"
    }
  };

  const current = config[type] || config.info;

  return (
    <div
      className={`professional-toast ${type}`}
      role={type === "error" ? "alert" : "status"}
    >
      <div className="toast-icon">
        {current.icon}
      </div>

      <div className="toast-content">
        <h4>{current.title}</h4>
        <p>{message}</p>
      </div>

      <button
        type="button"
        className="toast-close"
        aria-label="Dismiss notification"
        onClick={onClose}
      >
        ×
      </button>

      <div className="toast-progress" />
    </div>
  );
}
