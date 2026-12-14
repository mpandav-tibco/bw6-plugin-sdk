package com.acme.palettekit.junit;

import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

import org.junit.jupiter.api.extension.ExtendWith;

/**
 * Starts the headless BW engine for the annotated test class by invoking
 * {@code palettekit engine}, and fails the class if the engine does not start.
 */
@Retention(RetentionPolicy.RUNTIME)
@Target({ ElementType.TYPE, ElementType.METHOD })
@ExtendWith(BWEngineExtension.class)
public @interface BWEngineTest {

    /** Optional BW home; defaults to the CLI's own BW_HOME detection. */
    String bwHome() default "";

    /** Studio workspace with a BW Application launch configuration. */
    String workspace() default "";

    /** BW module and .application project directories. */
    String[] apps() default {};

    /** Optional BW test-suite XML. */
    String suite() default "";

    /** Optional report output file. */
    String reportOut() default "";

    int port() default 8090;

    int timeout() default 300;

    /** PaletteKit executable; defaults to {@code $palettekit.bin} or {@code palettekit} on PATH. */
    String palettekit() default "";
}
