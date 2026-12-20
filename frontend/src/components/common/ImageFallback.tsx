import { useState } from 'react';
import { ImageOff } from 'lucide-react';

interface ImageFallbackProps {
  src?: string | null;
  alt: string;
  className?: string;
  fallbackLabel?: string;
  loading?: 'lazy' | 'eager';
}

const ImageFallback = ({
  src,
  alt,
  className = '',
  fallbackLabel = 'Image unavailable',
  loading = 'lazy',
}: ImageFallbackProps) => {
  const [failed, setFailed] = useState(false);

  if (!src || failed) {
    return (
      <div
        role="img"
        aria-label={alt || fallbackLabel}
        className={`flex flex-col items-center justify-center gap-2 bg-muted/60 text-muted-foreground ${className}`}
      >
        <ImageOff className="h-7 w-7 opacity-50" />
        <span className="text-[11px]">{fallbackLabel}</span>
      </div>
    );
  }

  return (
    <img
      src={src}
      alt={alt}
      loading={loading}
      onError={() => setFailed(true)}
      className={className}
    />
  );
};

export default ImageFallback;
