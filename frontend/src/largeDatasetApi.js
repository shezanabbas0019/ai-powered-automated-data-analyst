const API = (
  import.meta.env.VITE_API_URL ||
  "http://127.0.0.1:8000"
).replace(/\/$/, "");

export async function largeApi(path, options = {}) {

  const response = await fetch(
    `${API}/large${path}`,
    options
  );

  const result = await response.json().catch(() => null);

  if (!response.ok) {

    const detail = result?.detail;

    throw new Error(
      typeof detail === "string"
        ? detail
        : Array.isArray(detail)
          ? detail.map(item => item.msg).join("; ")
          : `Request failed: HTTP ${response.status}`
    );

  }

  return result;

}


export function largePost(path, body) {

  return largeApi(path, {

    method: "POST",

    headers: {
      "Content-Type": "application/json"
    },

    body: JSON.stringify(body)

  });

}


export function uploadLargeDataset(
  file,
  token,
  onProgress
) {

  return new Promise((resolve, reject) => {

    const xhr = new XMLHttpRequest();

    xhr.open(
      "POST",
      `${API}/large/upload`
    );

    xhr.setRequestHeader(
      "Authorization",
      `Bearer ${token}`
    );

    xhr.upload.onprogress = (event) => {

      if (event.lengthComputable) {

        const percentage = Math.round(
          (event.loaded / event.total) * 100
        );

        onProgress(percentage);

      }

    };

    xhr.upload.onload = () => {
      onProgress(100);
    };

    xhr.onload = () => {

      let result;

      try {

        result = JSON.parse(xhr.responseText);

      } catch {

        reject(
          new Error("Invalid server response")
        );

        return;

      }

      if (xhr.status >= 200 && xhr.status < 300) {

        resolve(result);

      } else {

        const error = new Error(
          typeof result.detail === "string"
            ? result.detail
            : `Upload failed: HTTP ${xhr.status}`
        );

        error.status = xhr.status;

        reject(error);

      }

    };

    xhr.onerror = () => {

      reject(
        new Error("Unable to connect to backend")
      );

    };

    xhr.onabort = () => {

      reject(
        new Error("Upload cancelled")
      );

    };

    const form = new FormData();

    form.append("file", file);

    xhr.send(form);

  });

}