package com.acme.palettekit.junit;

import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

import org.junit.jupiter.api.extension.ExtendWith;

/**
 * Imports BusinessWorks projects into a temporary workspace and validates them
 * with the BW design-time console.
 */
@Retention(RetentionPolicy.RUNTIME)
@Target({ ElementType.TYPE, ElementType.METHOD })
@ExtendWith(BWDesignExtension.class)
public @interface BWDesignTest {

    /** Folder containing flat BW projects (modules and .application projects). */
    String projects();

    /** BW home, for example /opt/tibco/bw6/6.12. Defaults to $BW_HOME. */
    String bwHome() default "";

    /** Optional comma-separated modules; defaults to all modules in the workspace. */
    String modules() default "";
}
