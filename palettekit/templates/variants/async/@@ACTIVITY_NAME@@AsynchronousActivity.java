package @@BASE_PACKAGE@@.palette.@@PALETTE_LOWER@@.runtime;

import java.io.Serializable;

import com.tibco.bw.runtime.ActivityFault;
import com.tibco.bw.runtime.ActivityLifecycleFault;
import com.tibco.bw.runtime.ActivityRetryableFault;
import com.tibco.bw.runtime.AsyncActivity;
import com.tibco.bw.runtime.AsyncActivityController;
import com.tibco.bw.runtime.ProcessContext;
import com.tibco.bw.runtime.annotation.Property;
import com.tibco.bw.sharedresource.java.runtime.JavaGlobalInstanceResource;

import @@BASE_PACKAGE@@.palette.@@PALETTE_LOWER@@.model.@@PALETTE_LOWER@@.@@ACTIVITY_NAME@@;

/**
 * @@ACTIVITY_NAME@@ asynchronous activity scaffold.
 *
 * Implement the asynchronous work in execute(), store the result for the job
 * and return it from postExecute().
 */
public class @@ACTIVITY_NAME@@AsynchronousActivity<N> extends AsyncActivity<N> implements @@PALETTE_UPPER@@Constants {

    @Property
    public @@ACTIVITY_NAME@@ activityConfig;

    @@RESOURCE_FIELD@@

    @Override
    public void init() throws ActivityLifecycleFault {
        super.init();
    }

    @Override
    public void destroy() {
        super.destroy();
    }

    @Override
    public void execute(final N input, final ProcessContext<N> processContext,
                        final AsyncActivityController controller)
            throws ActivityFault, ActivityRetryableFault {
        try {
            // TODO: start the asynchronous work. Call controller.setDone(state)
            // when it is finished; postExecute() receives that state.
            controller.setDone(null);
        } catch (Exception e) {
            throw new ActivityFault(activityContext,
                    e.getMessage() == null ? e.getClass().getName() : e.getMessage(), e);
        }
    }

    @Override
    public N postExecute(final Serializable jobId, final ProcessContext<N> processContext)
            throws ActivityFault {
        // TODO: return the result stored for jobId
        return null;
    }

    @Override
    public void cancel(final ProcessContext<N> processContext) {
        // TODO: cancel outstanding work
    }
}
