package com.seekstars.muselauncher;

import android.content.Context;
import android.util.AttributeSet;
import android.view.View;
import android.view.ViewGroup;

/** A small wrapping layout for the timezone preset chips, with no extra UI dependencies. */
public final class TimezonePresetFlowLayout extends ViewGroup {
    private final int horizontalSpacing;
    private final int verticalSpacing;

    public TimezonePresetFlowLayout(Context context) {
        this(context, null);
    }

    public TimezonePresetFlowLayout(Context context, AttributeSet attrs) {
        this(context, attrs, 0);
    }

    public TimezonePresetFlowLayout(Context context, AttributeSet attrs, int defStyleAttr) {
        super(context, attrs, defStyleAttr);
        float density = getResources().getDisplayMetrics().density;
        horizontalSpacing = Math.round(6 * density);
        verticalSpacing = Math.round(6 * density);
    }

    @Override
    protected void onMeasure(int widthMeasureSpec, int heightMeasureSpec) {
        int widthMode = MeasureSpec.getMode(widthMeasureSpec);
        int widthSize = MeasureSpec.getSize(widthMeasureSpec);
        int availableWidth = widthMode == MeasureSpec.UNSPECIFIED
                ? Integer.MAX_VALUE
                : Math.max(0, widthSize - getPaddingLeft() - getPaddingRight());

        int x = 0;
        int y = 0;
        int lineHeight = 0;
        int widestLine = 0;
        int childState = 0;
        int childHeightSpec = getChildMeasureSpec(heightMeasureSpec,
                getPaddingTop() + getPaddingBottom(), LayoutParams.WRAP_CONTENT);

        for (int i = 0; i < getChildCount(); i++) {
            View child = getChildAt(i);
            if (child.getVisibility() == GONE) continue;
            LayoutParams params = child.getLayoutParams();
            int childWidthSpec = getChildMeasureSpec(widthMeasureSpec,
                    getPaddingLeft() + getPaddingRight(), params.width);
            child.measure(childWidthSpec, childHeightSpec);
            int childWidth = child.getMeasuredWidth();
            int childHeight = child.getMeasuredHeight();

            if (x > 0 && x + horizontalSpacing + childWidth > availableWidth) {
                widestLine = Math.max(widestLine, x);
                y += lineHeight + verticalSpacing;
                x = 0;
                lineHeight = 0;
            }
            if (x > 0) x += horizontalSpacing;
            x += childWidth;
            lineHeight = Math.max(lineHeight, childHeight);
            childState = combineMeasuredStates(childState, child.getMeasuredState());
        }
        widestLine = Math.max(widestLine, x);
        int desiredWidth = getPaddingLeft() + widestLine + getPaddingRight();
        int desiredHeight = getPaddingTop() + y + lineHeight + getPaddingBottom();
        setMeasuredDimension(
                resolveSizeAndState(Math.max(desiredWidth, getSuggestedMinimumWidth()),
                        widthMeasureSpec, childState),
                resolveSizeAndState(Math.max(desiredHeight, getSuggestedMinimumHeight()),
                        heightMeasureSpec, childState << MEASURED_HEIGHT_STATE_SHIFT));
    }

    @Override
    protected void onLayout(boolean changed, int left, int top, int right, int bottom) {
        int x = getPaddingLeft();
        int y = getPaddingTop();
        int lineHeight = 0;
        int rightLimit = right - left - getPaddingRight();

        for (int i = 0; i < getChildCount(); i++) {
            View child = getChildAt(i);
            if (child.getVisibility() == GONE) continue;
            int childWidth = child.getMeasuredWidth();
            int childHeight = child.getMeasuredHeight();
            if (x > getPaddingLeft() && x + horizontalSpacing + childWidth > rightLimit) {
                x = getPaddingLeft();
                y += lineHeight + verticalSpacing;
                lineHeight = 0;
            }
            if (x > getPaddingLeft()) x += horizontalSpacing;
            child.layout(x, y, x + childWidth, y + childHeight);
            x += childWidth;
            lineHeight = Math.max(lineHeight, childHeight);
        }
    }

    @Override
    protected LayoutParams generateDefaultLayoutParams() {
        return new LayoutParams(LayoutParams.WRAP_CONTENT, LayoutParams.WRAP_CONTENT);
    }

    @Override
    public LayoutParams generateLayoutParams(AttributeSet attrs) {
        return new LayoutParams(getContext(), attrs);
    }

    @Override
    protected LayoutParams generateLayoutParams(ViewGroup.LayoutParams params) {
        return new LayoutParams(params);
    }

    @Override
    protected boolean checkLayoutParams(ViewGroup.LayoutParams params) {
        return params instanceof LayoutParams;
    }
}
