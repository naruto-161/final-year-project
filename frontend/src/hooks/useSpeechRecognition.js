import { useState, useRef, useCallback, useEffect } from "react";

const useSpeechRecognition = () => {
  const [isRecording, setIsRecording] = useState(false);
  const [transcription, setTranscription] = useState("");
  const [status, setStatus] = useState("idle");
  const [audioData, setAudioData] = useState(null);
  const [error, setError] = useState(null);

  const socketRef = useRef(null);
  const mediaRecorderRef = useRef(null);
  const streamRef = useRef(null);

  const audioContextRef = useRef(null);
  const analyserRef = useRef(null);
  const animationFrameRef = useRef(null);

  const startAudioVisualization = useCallback((stream) => {
    try {
      const AudioContext = window.AudioContext || window.webkitAudioContext;
      if (!AudioContext) return;

      audioContextRef.current = new AudioContext();
      analyserRef.current = audioContextRef.current.createAnalyser();
      const source = audioContextRef.current.createMediaStreamSource(stream);
      source.connect(analyserRef.current);
      analyserRef.current.fftSize = 256;

      const bufferLength = analyserRef.current.frequencyBinCount;
      const dataArray = new Uint8Array(bufferLength);

      const updateVisualization = () => {
        if (!analyserRef.current) return;
        analyserRef.current.getByteFrequencyData(dataArray);
        setAudioData([...dataArray]);
        animationFrameRef.current = requestAnimationFrame(updateVisualization);
      };

      updateVisualization();
    } catch (err) {
      console.error("Visualization error:", err);
    }
  }, []);

  const stopAudioVisualization = useCallback(() => {
    if (animationFrameRef.current)
      cancelAnimationFrame(animationFrameRef.current);
    if (audioContextRef.current) {
      audioContextRef.current.close();
      audioContextRef.current = null;
    }
    setAudioData(null);
  }, []);

  const startRecording = useCallback(async () => {
    setError(null);
    setTranscription("");
    setStatus("connecting");

    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      streamRef.current = stream;

      startAudioVisualization(stream);

      const ws = new WebSocket("ws://localhost:8000/ws/asr");
      socketRef.current = ws;

      ws.onopen = () => {
        console.log("Connected to backend");
        setStatus("recording");
        setIsRecording(true);

        ws.send(JSON.stringify({ event: "start", sample_rate: 16000 }));

        const mediaRecorder = new MediaRecorder(stream, {
          mimeType: "audio/webm",
        });
        mediaRecorderRef.current = mediaRecorder;

        mediaRecorder.ondataavailable = (event) => {
          if (event.data.size > 0 && ws.readyState === WebSocket.OPEN) {
            ws.send(event.data);
          }
        };

        mediaRecorder.start(250);
      };

      ws.onmessage = (event) => {
        try {
          const data = JSON.parse(event.data);

          if (data.type === "partial") {
            setTranscription(data.text);
          } else if (data.type === "final") {
            setTranscription(data.text);
            ws.close();
          } else if (data.type === "error") {
            setError(data.error);
            setStatus("error");
          }
        } catch (e) {
          console.error("Error parsing WS message", e);
        }
      };

      ws.onerror = (e) => {
        console.error("WebSocket error:", e);
        setError("WebSocket connection failed");
        setStatus("error");
        stopRecording();
      };

      ws.onclose = () => {
        console.log("WebSocket closed");
        setStatus("idle");
      };
    } catch (err) {
      console.error("Error accessing microphone:", err);
      setError("Unable to access microphone. Please check permissions.");
      setStatus("error");
    }
  }, [status, startAudioVisualization]);

  const stopRecording = useCallback(() => {
    if (
      mediaRecorderRef.current &&
      mediaRecorderRef.current.state !== "inactive"
    ) {
      mediaRecorderRef.current.stop();
      mediaRecorderRef.current = null;
    }

    if (streamRef.current) {
      streamRef.current.getTracks().forEach((track) => track.stop());
      streamRef.current = null;
    }

    stopAudioVisualization();

    if (socketRef.current) {
      if (socketRef.current.readyState === WebSocket.OPEN) {
        socketRef.current.send(JSON.stringify({ event: "end" }));
      }
      socketRef.current = null;
    }

    setIsRecording(false);
    setStatus("idle");
  }, [stopAudioVisualization]);

  const clearTranscription = useCallback(() => {
    setTranscription("");
    setStatus("idle");
    setError(null);
  }, []);

  useEffect(() => {
    return () => {
      stopRecording();
    };
  }, []);

  return {
    isRecording,
    transcription,
    status,
    audioData,
    error,
    startRecording,
    stopRecording,
    clearTranscription,
  };
};

export default useSpeechRecognition;
