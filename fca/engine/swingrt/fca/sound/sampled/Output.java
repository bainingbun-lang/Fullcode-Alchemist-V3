package fca.sound.sampled;

public final class Output {
    static volatile boolean suspended;
    public static void suspend(boolean value) { suspended = value; }
}
