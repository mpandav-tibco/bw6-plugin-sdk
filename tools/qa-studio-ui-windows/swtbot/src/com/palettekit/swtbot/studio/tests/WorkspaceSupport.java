package com.palettekit.swtbot.studio.tests;

import java.io.File;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;

import org.eclipse.core.resources.IProject;
import org.eclipse.core.resources.IProjectDescription;
import org.eclipse.core.resources.IWorkspaceRoot;
import org.eclipse.core.resources.ResourcesPlugin;
import org.eclipse.core.runtime.NullProgressMonitor;

/** Workspace import helpers using the Eclipse resource API (no wizard dialogs). */
public final class WorkspaceSupport {

    private WorkspaceSupport() {
    }

    public static Path projectsDir() {
        String value = System.getenv("PALETTEKIT_UI_KIT_PROJECTS");
        if (value == null || value.trim().isEmpty()) {
            throw new IllegalStateException("PALETTEKIT_UI_KIT_PROJECTS is not set");
        }
        return Paths.get(value);
    }

    public static Path outputDir() {
        String value = System.getenv("PALETTEKIT_UI_OUTPUT");
        if (value == null || value.trim().isEmpty()) {
            return Paths.get(System.getProperty("java.io.tmpdir"), "palettekit-studio-ui-output");
        }
        return Paths.get(value);
    }

    /**
     * Import a copied kit project into the running workspace by pointing the
     * project description at the copy directory. The copy directory already
     * contains the original {@code .project} and resources.
     */
    public static IProject importProject(final String name) throws Exception {
        final Path source = projectsDir().resolve(name);
        if (!Files.isDirectory(source)) {
            throw new IllegalStateException("Copied kit project not found: " + source);
        }
        final Exception[] failure = new Exception[1];
        final IProject[] result = new IProject[1];
        ResourcesPlugin.getWorkspace().run(monitor -> {
            try {
                IWorkspaceRoot root = ResourcesPlugin.getWorkspace().getRoot();
                IProject project = root.getProject(name);
                if (!project.exists()) {
                    IProjectDescription description =
                            ResourcesPlugin.getWorkspace().newProjectDescription(name);
                    description.setLocation(new org.eclipse.core.runtime.Path(
                            new File(source.toAbsolutePath().toString()).getAbsolutePath()));
                    project.create(description, new NullProgressMonitor());
                }
                if (!project.isOpen()) {
                    project.open(new NullProgressMonitor());
                }
                project.refreshLocal(org.eclipse.core.resources.IResource.DEPTH_INFINITE,
                        new NullProgressMonitor());
                result[0] = project;
            } catch (Exception e) {
                failure[0] = e;
            }
        }, new NullProgressMonitor());
        if (failure[0] != null) {
            throw failure[0];
        }
        return result[0];
    }
}
