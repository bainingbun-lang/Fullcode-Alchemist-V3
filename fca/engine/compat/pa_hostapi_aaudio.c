/* PortAudio has no Android backend and falls back to its empty skeleton: this takes the skeleton's place. */
#include <aaudio/AAudio.h>
#include <stdatomic.h>
#include <string.h>
#include "pa_cpuload.h"
#include "pa_hostapi.h"
#include "pa_process.h"
#include "pa_stream.h"
#include "pa_util.h"

typedef struct {
    PaUtilHostApiRepresentation api;
    PaUtilStreamInterface callbacks;
    PaDeviceInfo device;
    PaDeviceInfo *devices[1];
} Api;

typedef struct {
    PaUtilStreamRepresentation base;
    PaUtilCpuLoadMeasurer load;
    PaUtilBufferProcessor processor;
    AAudioStream *aaudio;
    int started;
    atomic_int active;
} Stream;

static void finished(Stream *s) {
    if (atomic_exchange(&s->active, 0) && s->base.streamFinishedCallback)
        s->base.streamFinishedCallback(s->base.userData);
}

static aaudio_data_callback_result_t render(AAudioStream *aaudio, void *user, void *data, int32_t frames) {
    Stream *s = user;
    PaTime now = PaUtil_GetTime();
    PaStreamCallbackTimeInfo time = {0, now, now + s->base.streamInfo.outputLatency};
    int result = paContinue;
    unsigned long done;
    PaUtil_BeginCpuLoadMeasurement(&s->load);
    PaUtil_BeginBufferProcessing(&s->processor, &time, 0);
    PaUtil_SetOutputFrameCount(&s->processor, frames);
    PaUtil_SetInterleavedOutputChannels(&s->processor, 0, data, 0);
    done = PaUtil_EndBufferProcessing(&s->processor, &result);
    PaUtil_EndCpuLoadMeasurement(&s->load, done);
    if (result == paContinue)
        return AAUDIO_CALLBACK_RESULT_CONTINUE;
    finished(s);
    return AAUDIO_CALLBACK_RESULT_STOP;
}

static void failed(AAudioStream *aaudio, void *user, aaudio_result_t error) {
    finished(user);
}

static PaError hostError(aaudio_result_t error) {
    PaUtil_SetLastHostErrorInfo(paInDevelopment, error, AAudio_convertResultToText(error));
    return paUnanticipatedHostError;
}

static PaError check(const PaStreamParameters *input, const PaStreamParameters *output) {
    if (input) return paInvalidChannelCount; /* shortcut: playback only, recording needs RECORD_AUDIO and an input stream */
    if (!output || output->device != 0) return paInvalidDevice;
    if (output->channelCount < 1 || output->channelCount > 2) return paInvalidChannelCount;
    if (output->sampleFormat & paCustomFormat) return paSampleFormatNotSupported;
    return paNoError;
}

static PaError isFormatSupported(struct PaUtilHostApiRepresentation *api, const PaStreamParameters *input,
                                 const PaStreamParameters *output, double rate) {
    PaError error = check(input, output);
    return error ? error : paFormatIsSupported;
}

static PaError openStream(struct PaUtilHostApiRepresentation *api, PaStream **result, const PaStreamParameters *input,
                          const PaStreamParameters *output, double rate, unsigned long frames, PaStreamFlags flags,
                          PaStreamCallback *callback, void *user) {
    AAudioStreamBuilder *builder;
    aaudio_result_t opened;
    Stream *s;
    PaError error = check(input, output);
    if (error) return error;
    if (!callback) return paNullCallback; /* shortcut: no blocking streams, add AAudioStream_write if a project needs them */
    if (!(s = PaUtil_AllocateMemory(sizeof *s))) return paInsufficientMemory;
    memset(s, 0, sizeof *s);
    PaUtil_InitializeStreamRepresentation(&s->base, &((Api *)api)->callbacks, callback, user);
    PaUtil_InitializeCpuLoadMeasurer(&s->load, rate);
    error = PaUtil_InitializeBufferProcessor(&s->processor, 0, paFloat32, paFloat32, output->channelCount,
                                             output->sampleFormat, paFloat32, rate, flags, frames, 0,
                                             paUtilUnknownHostBufferSize, callback, user);
    if (error) {
        PaUtil_FreeMemory(s);
        return error;
    }
    opened = AAudio_createStreamBuilder(&builder);
    if (opened == AAUDIO_OK) {
        AAudioStreamBuilder_setChannelCount(builder, output->channelCount);
        AAudioStreamBuilder_setSampleRate(builder, (int32_t)rate);
        AAudioStreamBuilder_setFormat(builder, AAUDIO_FORMAT_PCM_FLOAT);
        AAudioStreamBuilder_setDataCallback(builder, render, s);
        AAudioStreamBuilder_setErrorCallback(builder, failed, s);
        opened = AAudioStreamBuilder_openStream(builder, &s->aaudio);
        AAudioStreamBuilder_delete(builder);
    }
    if (opened != AAUDIO_OK) {
        PaUtil_TerminateBufferProcessor(&s->processor);
        PaUtil_FreeMemory(s);
        return hostError(opened);
    }
    s->base.streamInfo.sampleRate = AAudioStream_getSampleRate(s->aaudio);
    s->base.streamInfo.outputLatency = AAudioStream_getBufferSizeInFrames(s->aaudio) / rate;
    *result = (PaStream *)s;
    return paNoError;
}

static PaError startStream(PaStream *stream) {
    Stream *s = (Stream *)stream;
    aaudio_result_t result;
    PaUtil_ResetBufferProcessor(&s->processor);
    atomic_store(&s->active, 1);
    if ((result = AAudioStream_requestStart(s->aaudio)) != AAUDIO_OK) {
        atomic_store(&s->active, 0);
        return hostError(result);
    }
    s->started = 1;
    return paNoError;
}

static PaError stopStream(PaStream *stream) {
    Stream *s = (Stream *)stream;
    aaudio_stream_state_t state = AAUDIO_STREAM_STATE_STOPPING;
    AAudioStream_requestStop(s->aaudio);
    AAudioStream_waitForStateChange(s->aaudio, state, &state, 1000000000);
    finished(s);
    s->started = 0;
    return paNoError;
}

static PaError closeStream(PaStream *stream) {
    Stream *s = (Stream *)stream;
    AAudioStream_close(s->aaudio);
    PaUtil_TerminateBufferProcessor(&s->processor);
    PaUtil_TerminateStreamRepresentation(&s->base);
    PaUtil_FreeMemory(s);
    return paNoError;
}

static PaError isStopped(PaStream *stream) { return !((Stream *)stream)->started; }
static PaError isActive(PaStream *stream) { return atomic_load(&((Stream *)stream)->active); }
static PaTime streamTime(PaStream *stream) { return PaUtil_GetTime(); }
static double cpuLoad(PaStream *stream) { return PaUtil_GetCpuLoad(&((Stream *)stream)->load); }
static void terminate(struct PaUtilHostApiRepresentation *api) { PaUtil_FreeMemory(api); }

PaError PaSkeleton_Initialize(PaUtilHostApiRepresentation **result, PaHostApiIndex index) {
    Api *a = PaUtil_AllocateMemory(sizeof *a);
    if (!a) return paInsufficientMemory;
    memset(a, 0, sizeof *a);
    a->device = (PaDeviceInfo){.structVersion = 2, .name = "Android", .hostApi = index, .maxOutputChannels = 2,
                               .defaultLowOutputLatency = 0.04, .defaultHighOutputLatency = 0.1,
                               .defaultSampleRate = 48000};
    a->devices[0] = &a->device;
    a->api.info = (PaHostApiInfo){.structVersion = 1, .type = paInDevelopment, .name = "AAudio", .deviceCount = 1,
                                  .defaultInputDevice = paNoDevice, .defaultOutputDevice = 0};
    a->api.deviceInfos = a->devices;
    a->api.Terminate = terminate;
    a->api.OpenStream = openStream;
    a->api.IsFormatSupported = isFormatSupported;
    PaUtil_InitializeStreamInterface(&a->callbacks, closeStream, startStream, stopStream, stopStream, isStopped,
                                     isActive, streamTime, cpuLoad, PaUtil_DummyRead, PaUtil_DummyWrite,
                                     PaUtil_DummyGetReadAvailable, PaUtil_DummyGetWriteAvailable);
    *result = &a->api;
    return paNoError;
}

/* the build without a backend leaves this table empty */
PaUtilHostApiInitializer *paHostApiInitializers[] = {PaSkeleton_Initialize, 0};
