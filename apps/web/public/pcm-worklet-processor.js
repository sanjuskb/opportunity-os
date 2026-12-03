class PcmCaptureWorkletProcessor extends AudioWorkletProcessor {
  process(inputs) {
    const channelData = inputs[0]?.[0];
    if (channelData && channelData.length > 0) {
      this.port.postMessage(channelData.slice(0));
    }
    return true;
  }
}

registerProcessor('pcm-capture-worklet', PcmCaptureWorkletProcessor);
